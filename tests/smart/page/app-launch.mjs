// SPDX-License-Identifier: GPL-3.0-or-later
/* USEFUL FROM THE FIRST SECOND (lib/lastknown.py, docs/app.md "The launch"): while the answers a page asks for at load are
   still to come, it draws what the last launch knew, faded and, where a tap would act on it, not tappable; this launch's
   answer is drawn in its place.  And no door of the hub waits for the studio to load. */
import { page } from '../stage.mjs';

const PAGES = [
  {name: 'the hub', at: '/', asks: /__hub\/counts/, content: () => { const n = document.querySelector('template[data-hub-count="nbooks"][data-filled]'); return n && n.previousElementSibling ? n.previousElementSibling.textContent : null; }, same: true},
  {name: 'the Words door', at: '/words/?all', asks: /words\/api\/overview|appholds|takebar/, content: () => { const r = document.querySelector('[data-words-page] .wd-langs'); if (!r) return null; const c = r.cloneNode(true); c.querySelectorAll('[data-tb-none],.tb-wtake').forEach(e => e.remove()); return c.textContent.replace(/\s+/g, ' ').trim(); }, same: true},
  {name: 'a pair of words', at: '/words/it-en/', asks: /words\/api\/state/, inert: true, content: () => { const p = document.querySelector('[data-words-page] [data-pack-state]'); return p ? p.getAttribute('data-pack-state') + ': ' + p.textContent.trim() : null; }},
  {name: 'Settings', at: '/m/settings/', asks: /m\/settings\/api\/(summary|holds)/, content: () => { const d = document.querySelector('[data-said="devices"]'), h = document.querySelector('[data-said="backups"]'); return d && d.textContent && h && h.textContent ? d.textContent + ' | ' + h.textContent : null; }},
  {name: 'Devices', at: '/m/settings/devices/', asks: /settings\/api\/devices\/(state|overview)|m\/settings\/api\/summary/, inert: true, content: () => { const me = document.querySelector('[data-me] [data-name]'), p = document.querySelector('[data-partners] [data-partner] h3'); return me && p ? me.textContent + ' | ' + p.textContent : null; }},
];
const marks = t => t.see(() => { const m = [...document.querySelectorAll('[data-last-known]')]; return {n: m.length, inert: m.some(e => e.inert), said: m.map(e => e.innerText).join('\n')}; });

/* what is drawn faded still reads: each text run under a mark, laid over what is behind it at the mark's opacity, is 4.5 : 1
   where unfaded it is the page's ink (7 : 1), 3 : 1 where it is a dim line */
export const faded = theme => {
  document.documentElement.setAttribute('data-theme', theme); if (document.body.hasAttribute('data-theme')) document.body.setAttribute('data-theme', theme);
  const rgb = s => { const v = (s.match(/rgba?\(([^)]+)\)/) || ['', ''])[1].split(/[ ,/]+/).filter(Boolean).map(Number); return v.length ? {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1} : null; };
  const lum = c => { const f = x => { x /= 255; return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const ratio = (f, b) => { const a = lum(f), c = lum(b); return (Math.max(a, c) + 0.05) / (Math.min(a, c) + 0.05); }, mix = (f, b, a) => ({r: a * f.r + (1 - a) * b.r, g: a * f.g + (1 - a) * b.g, b: a * f.b + (1 - a) * b.b});
  const ground = e => { for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor); if (c && c.a >= 0.99) return [n, c]; } return [null, {r: 255, g: 255, b: 255}]; };
  const out = {of: 0, bad: []};
  for (const F of document.querySelectorAll('[data-last-known]')) {
    if (!F.getClientRects().length) continue;
    let op = 1; for (let n = F; n; n = n.parentElement) op *= +getComputedStyle(n).opacity;
    const behind = ground(F.parentElement)[1];
    for (const e of [F, ...F.querySelectorAll('*')]) {
      if (!e.getClientRects().length || getComputedStyle(e).visibility === 'hidden' || ![...e.childNodes].some(t => t.nodeType === 3 && t.textContent.trim())) continue;
      const fg = rgb(getComputedStyle(e).color), [bn, bc] = ground(e), inside = bn && F.contains(bn), bg = inside ? mix(bc, behind, op) : bc, plain = ratio(fg, bc), drawn = ratio(mix(fg, inside ? behind : bc, op), bg);
      out.of++; if (drawn < (plain >= 7 ? 4.5 : 3)) out.bad.push(`«${e.textContent.trim().slice(0, 30)}» ${drawn.toFixed(1)} : 1`);
    }
  }
  return out;
};

page('the first launch: nothing is invented', {scene: 'app/the next launch', form: 'phone'}, async t => {
  const h = t.holdAnswer(PAGES[0].asks);
  await t.open('/');
  t.eq([h.seen > 0, await t.see(PAGES[0].content), (await marks(t)).n], [true, null, 0], 'the hub, its counts still to come and nothing kept: no count is drawn, nothing is marked');
  await h.go();
  t.has(await t.see(PAGES[0].content), /\d/, 'and then they are');
});
for (const P of PAGES) page(`the next launch: ${P.name}`, {scene: 'app/the next launch', form: 'phone'}, async t => {
  await t.open(P.at);
  const fresh = await t.see(P.content);
  t.ok(fresh && !(await marks(t)).n, 'the last launch drew it with its answers', fresh);
  t.eq(await t.later('a new launch'), true, 'what it knew is kept in a file');
  const h = t.holdAnswer(P.asks);
  await t.open(P.at);
  const m = await marks(t), now = await t.see(P.content);
  t.ok(h.seen > 0 && now, 'its content is there while its answer is still to come', now);
  t.ok(m.n > 0, 'and marked as what the last launch knew');
  if (P.same) t.eq(now, fresh, 'the same as the last answer');
  if (P.inert) t.ok(m.inert, 'a tap on it does nothing yet');
  if (m.n) t.lacks(m.said + '.', /syncing now|cannot be reached|● reachable/, 'it never says that a computer can be reached, or that a sync runs');
  for (const theme of ['light', 'dark', 'sepia']) { const f = await t.see(faded, theme); t.ok(f.of > 0 && !f.bad.length, `faded, it still reads in ${theme}`, f); }
  await h.go();
  const after = await marks(t);
  t.eq([after.n, await t.see(() => document.querySelectorAll('[inert]').length), await t.see(P.content) !== null], [0, 0, true], 'this launch\'s answer is drawn in its place, live');
});
page('the decks door while the studio loads', {scene: 'app/the studio still loading', form: 'phone'}, async t => {
  const h = t.holdAnswer(/exercises\/api\/decks/), names = () => t.see(() => [...document.querySelectorAll('#deck-cards > *')].filter(e => e.getClientRects().length).map(e => e.innerText.split('\n')[0]));
  for (const [door, at] of [['/books/', '/m/books/'], ['/youtube/', '/m/videos/'], ['/exercises/', '/exercises/']]) {
    await t.open('/');
    await t.press(`a.m-door[href="${door}"]`);
    t.eq(await t.see(() => location.pathname), at, `the hub's door to ${at} opens`);
    t.ok(await t.see(() => [...document.querySelectorAll('.m-book, .m-card, #deck-cards > *')].filter(e => e.getClientRects().length).length) > 0, `and ${at} shows what is there`, (await t.see(() => document.body.innerText)).slice(0, 300));
  }
  const drawn = await names();
  t.eq([drawn.length, await t.see(() => { const c = document.querySelector('#deck-cards'); return [c.hasAttribute('data-last-known'), c.inert]; })], [3, [true, true]], 'the three decks are the last launch\'s: faded, and not to be tapped yet');
  for (const theme of ['light', 'dark', 'sepia']) { const f = await t.see(faded, theme); t.ok(f.of > 0 && !f.bad.length, `faded, they still read in ${theme}`, f); }
  await t.later('the studio has loaded');
  await h.go();
  t.eq([await names(), await t.see(() => { const c = document.querySelector('#deck-cards'); return [c.hasAttribute('data-last-known'), c.inert]; })], [drawn, [false, false]], 'the studio loaded: this launch\'s cards in their place, live');
});
