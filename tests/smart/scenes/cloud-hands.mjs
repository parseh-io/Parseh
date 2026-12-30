// SPDX-License-Identifier: GPL-3.0-or-later
/* What the tests of the gloss clouds share: the cloud and the dictionary's sheet as they are drawn (lib/parseh.js Parseh.dictSheet), a caption reached, a finger drawn across. */
export const w = n => `main .p1 .w[data-c="${n}"]`, row = n => `main .p2 .row[data-c="${n}"] .fa`, seg = (i, j = 0) => `#segs .seg[data-i="${i}"] .w[data-j="${j}"]`;
export const cloud = t => t.see(() => { const c = document.getElementById('cloud'); return c && !c.hidden ? c.textContent.replace(/\s+/g, ' ').trim() : ''; });
export const lines = t => t.see(() => [...document.getElementById('cloud').children].filter(c => c.matches('.ctext, .kana, .tr, .voc, .en, .note, .unwritten')).map(c => [c.className, c.textContent.replace(/\s+/g, ' ').trim()]));
/* what is open: nothing at all is all false */
export const CLOSED = {sheet: false, cloud: false, lit: false, marked: false, entry: false};
export const open = t => t.see(() => ({sheet: !!document.querySelector('.m-dback'), cloud: !document.getElementById('cloud').hidden, lit: !!document.querySelector('.w.hot, .fa.hot'), marked: !!document.querySelector('.m-dword'), entry: !!(history.state && history.state.parsehDictSheet)}));
/* the cloud stands just over or just under its phrase */
export const beside = t => t.see(() => { const c = document.getElementById('cloud').getBoundingClientRect(), w = document.querySelector('.hot').getBoundingClientRect(), up = w.top - c.bottom, down = c.top - w.bottom; return (up >= -1 && up < 24 || down >= -1 && down < 24) && c.left < w.right && c.right > w.left; });
export const shows = (t, head) => t.see(h => { const d = document.querySelector('.m-dsheet .m-dsbody'), x = d ? d.textContent.replace(/\s+/g, ' ') : ''; return x.includes(h) && x.includes('a test dictionary'); }, head);
export const dictionary = t => t.press('#cloud .mkdict', {scroll: false});
/* The sheet: `size` "whole" (as tall as what it holds) or "most" (86% of the screen, its body scrolling); `word` "clear" (seen over the sheet, under what is pinned at the top) or
   "covered" (no room for it: left where it was), or what is wrong with it. */
export const sheet = t => t.see(() => {
  const back = document.querySelector('.m-dback'), s = back && back.querySelector('.m-dsheet');
  if (!s) return null;
  const b = s.querySelector('.m-dsbody'), r = s.getBoundingClientRect(), most = parseFloat(getComputedStyle(s).maxHeight), holds = s.querySelector('.m-dshead').offsetHeight + b.scrollHeight, w = document.querySelector('.m-dword'), at = w && w.getBoundingClientRect();
  let word = 'not marked';
  if (w && w.classList.contains('hot')) {
    let roof = 0;
    for (const e of document.querySelectorAll('header, #playerwrap')) { const q = e.getBoundingClientRect(); if (/fixed|sticky/.test(getComputedStyle(e).position) && q.left < at.right && q.right > at.left && q.top < innerHeight / 2) roof = Math.max(roof, q.bottom); }
    back.style.pointerEvents = 'none'; const x = document.elementFromPoint(at.left + at.width / 2, at.top + at.height / 2); back.style.pointerEvents = '';
    const seen = !!x && w.contains(x) && at.top >= roof - .5 && at.bottom <= innerHeight, room = r.top - roof >= at.height + 12;
    word = !seen ? 'under what is pinned, or off the screen' : room ? (at.bottom <= r.top + .5 ? 'clear' : 'not clear, with room for it') : at.bottom > r.top ? 'covered' : 'neither clear nor covered';
  }
  return {size: Math.abs(r.height - Math.min(holds, most)) > 1.5 || s.style.maxHeight ? `${r.height} of ${holds}, at most ${most}` : holds > most + 1 ? 'most' : 'whole', word, foot: r.bottom >= innerHeight - 1 && (r.width >= innerWidth - 1 || innerWidth > innerHeight) && r.height <= innerHeight * .86 + 1,
    scrolls: [...s.querySelectorAll('*')].filter(e => /auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 1).map(e => e.className), gloss: [...s.querySelectorAll('.m-dsgl > *')].map(e => e.className),
    cloud: !document.getElementById('cloud').hidden, inCloud: !!document.querySelector('#cloud .dict'), paused: window.ParsehPlayer ? ParsehPlayer.paused() : null};
});
/* how the language's own words are set in the sheet: [text, lang, direction, isolated, in the language's face] */
export const written = t => t.see(() => {
  const s = document.querySelector('.m-dsheet'), p = document.createElement('span'), cs = e => getComputedStyle(e); p.style.fontFamily = 'var(--tl-font)'; document.body.append(p); const face = cs(p).fontFamily; p.remove();
  const say = e => [e.firstChild.textContent.trim(), e.getAttribute('lang'), cs(e).direction, cs(e).unicodeBidi, cs(e).fontFamily === face];
  return {title: say(s.querySelector('.m-dstitle')), words: [...s.querySelectorAll('.dwd')].map(say), hits: [...s.querySelectorAll('.dhit')].map(h => { const x = h.querySelector('.dpos'), tl = h.querySelector('.m-dtl'); return {head: say(h.querySelector('.m-dhw')), tl: tl ? tl.textContent.trim() : '', pos: x.textContent.trim(), label: cs(x).borderTopStyle === 'solid',
    senses: [...h.querySelectorAll('.dsense')].map(x => { const n = x.querySelector('.m-dsn'); return n.textContent + ' ' + x.textContent.slice(n.textContent.length).trim(); }), apart: [...h.querySelectorAll('.dhead2, .dsense')].map(x => x.getBoundingClientRect().top).every((y, i, a) => !i || y > a[i - 1] + 4)}; })};
});
/* a finger from the middle of `sel`, dy down, `ms` of the page's time between its steps */
export async function swipe(t, sel, dy, {ms = 0, at = .3, steps = 8} = {}) {
  const [x, y] = await t.see(([s, at]) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.max(12, r.height * at)]; }, [sel, at]);
  const send = (type, y) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints: y === undefined ? [] : [{x, y}]});
  await send('touchStart', y);
  for (let k = 1; k <= steps; k++) { await send('touchMove', y + dy * k / steps - (k === steps ? Math.sign(dy) : 0)); if (ms) await t.move(ms); }
  // it rests before it lifts: lifted on the move, the browser's own fling would take the next tap
  for (let k = 0; k < 12; k++) { await t.drawn(); await send('touchMove', y + dy - (k % 2) * Math.sign(dy) * .5); }
  await send('touchEnd'); await t.settle();
}
/* a video stopped on its n-th caption */
export async function caption(t, n) { await t.see(n => { ParsehPlayer.pause(); ParsehPlayer.seek([0.5, 2.5, 4.5, 6.5][n]); ParsehPlayer.ungloss(); }, n); await t.move(600); }
export const theme = async (t, name) => { await t.see(n => { Parseh.theme.set(n); }, name); await t.settle(); };
/* A recording that stands still but where the test takes it: play and pause are the page's, said as a real one says them, and `await reaches(t, 3.9)` brings it there.  (The browser's own plays by its own
   clock, which the page's does not hold; one of those plays in reader-later.mjs.)  Asked for before the page opens. */
export const recording = t => t.page.addInitScript(() => {
  let still = true, at = 0;
  const A = HTMLMediaElement.prototype, say = (e, ...names) => Promise.resolve().then(() => names.forEach(n => { if (window.__ev && (n === 'play' || n === 'pause')) window.__ev.push(n); e.dispatchEvent(new Event(n)); }));
  Object.defineProperty(A, 'paused', {configurable: true, get: () => still});
  Object.defineProperty(A, 'currentTime', {configurable: true, get: () => at, set(v) { at = +v; say(this, 'seeking', 'timeupdate', 'seeked'); }});
  A.play = function () { if (still) { still = false; say(this, 'play', 'playing'); } return Promise.resolve(); };
  A.pause = function () { if (!still) { still = true; say(this, 'timeupdate', 'pause'); } };
  window.__reaches = v => { at = v; document.getElementById('audio').dispatchEvent(new Event('timeupdate')); };
});
export const reaches = async (t, v) => { await t.see(v => { window.__reaches(v); }, v); };
