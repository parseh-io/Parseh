// SPDX-License-Identifier: GPL-3.0-or-later
/* What the page tests of the dictionaries share: the ink against its ground, the theme, a phrase of a book pointed at. */

/* a book with no recording asks for its times, and has none */
export const READER = {refusals: [/timings\.json/]};

export const choose = (t, code, v) => t.post('/__prefs', {settings: {['dict_lookup:' + code]: {v}}, by: 'test'});
/* the theme is a synced setting, and the app has one of its own: put where the page reads it, before it is opened */
export const theme = (t, v) => t.post('/__prefs', {settings: {parseh_theme: {v}}, by: 'test'});

/* the ink of the first element of `sel` in sight, as it is seen (its opacities with it), on the ground under it: a ratio */
export const contrast = (t, sel) => t.see(sel => {
  const e = [...document.querySelectorAll(sel)].find(x => x.getClientRects().length); if (!e) return 0;
  const rgb = c => c.match(/[\d.]+/g).map(Number), clear = c => { const v = rgb(c); return v.length > 3 && v[3] === 0; };
  let g = e, seen = 1;
  while (g && clear(getComputedStyle(g).backgroundColor)) g = g.parentElement;
  for (let a = e; a; a = a.parentElement) seen *= +getComputedStyle(a).opacity;
  const ground = g ? rgb(getComputedStyle(g).backgroundColor).slice(0, 3) : [255, 255, 255], ink = rgb(getComputedStyle(e).color).slice(0, 3).map((x, i) => x * seen + ground[i] * (1 - seen));
  const lum = v => { const [r, g, b] = v.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const a = lum(ink), b = lum(ground);
  return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
}, sel);

/* the open book asked about a phrase: the mouse over it, or a tap, its dictionary switched on; `sel` is what must come
   (where the gloss comes first, the dictionary is a button of it) */
export async function point(t, text, sel, path) {
  /* global setHover, DICT, dictSwitch, dictBtn, SRC */
  await t.open(path || t.notes.path);
  await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); });
  await t.settle();
  const n = await t.see(x => SRC.findIndex(s => s && s[1] === x), text), at = `.p1 [data-c="${n}"]`;
  if (t.size.mouse) await t.over(at); else await t.press(at);
  if (!await t.count(sel)) await t.press(':is(#cloud:not([hidden]), .m-dsheet) .mkdict');
}

/* a video with no film: YouTube's player as far as Parseh asks it, there before the page is (the captions, the panels and
   the lists are Parseh's own).  Its time stands but for t.see(() => { __film.at = 12; }) */
export const PLAYER = {refusals: [/timings\.json/, /waveform\.json/], storage: {yt_dict: '1'}};
export const film = t => t.page.addInitScript(() => {
  const F = window.__film = {at: 0, going: false};
  window.YT = {PlayerState: {ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5}, Player: function (_el, o) {
    Object.assign(this, {getCurrentTime: () => F.at, getDuration: () => 600, seekTo: s => { F.at = +s || 0; }, playVideo: () => { F.going = true; }, pauseVideo: () => { F.going = false; },
      getPlayerState: () => F.going ? 1 : 2, getPlaybackRate: () => 1, setPlaybackRate() {}, mute() {}, unMute() {}, isMuted: () => false, getVolume: () => 100, setVolume() {}, destroy() {}});
    queueMicrotask(() => { if (o.events && o.events.onReady) o.events.onReady({target: this}); });
  }};
});
/* the open video asked about a phrase of its captions */
export async function pointFilm(t, text, sel, path) {
  await t.open(path || t.notes.path);
  const at = await t.see(x => { const w = [...document.querySelectorAll('#segs .seg .w[data-j]')].find(w => (w.querySelector('.fa') || w).textContent.trim() === x); return w && `#segs .seg[data-i="${w.closest('.seg').dataset.i}"] .w[data-j="${w.dataset.j}"]`; }, text);
  if (t.size.mouse) {
    await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), at);         // under the film, which stays at the top
    await t.settle();
    const {x, y} = await t.at(at);
    await t.page.mouse.move(x, y);
    await t.settle();
  } else await t.press(at);
  if (!await t.count(sel)) await t.press(':is(#cloud:not([hidden]), .m-dsheet) .mkdict');
}
