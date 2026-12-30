// SPDX-License-Identifier: GPL-3.0-or-later
// A page opened as a new browser opens it, every script but the head's own held back until the page is drawn; and what its bar did then.
import { wrong } from '../../lib/barrooms.mjs';
export { wrong };
/* in the page: how tall the bar on the screen is and where the first thing under it begins, each time something of it is drawn in another size */
function watch() {
  const S = globalThis.__S = [], vis = e => !!e && e.getClientRects().length > 0, worded = new WeakSet();
  const bar = globalThis.__bar = () => [...document.querySelectorAll('.parseh-bar, header.topbar, header.m-topbar, body > .dk-bar, body > header')].find(vis);
  const words = e => { if (!worded.has(e) && e.textContent.trim()) worded.add(e); return worded.has(e); };
  const sample = globalThis.__sample = () => {
    // where the bar is not there yet, everything the page has drawn: whichever of it is the first thing under the bar in the end is looked for in these
    const b = bar(), at = {}, fixed = b && getComputedStyle(b).position === 'fixed';
    const under = [...document.body?.children || [], ...document.querySelectorAll('main')].filter(e => e !== b && !/SCRIPT|STYLE/.test(e.tagName) && vis(e) && e.offsetHeight > 0 && (e.id === 'playerwrap' || !/fixed|absolute/.test(getComputedStyle(e).position) && words(e)));
    for (const e of under) { const k = e.id || String(e.className).split(' ')[0] || e.tagName; if (!(k in at)) at[k] = fixed && scrollY ? parseFloat(getComputedStyle(document.body).paddingTop) : Math.round((e.getBoundingClientRect().top + scrollY) * 10) / 10; }
    const first = b && under.find(e => b.compareDocumentPosition(e) & 4);
    if (under.length) S.push([b ? b.offsetHeight : 0, at, first && (first.id || String(first.className).split(' ')[0] || first.tagName)]);
  };
  // drawn again with the bar, the page or what is in it of another size: looked at (every frame of the page's clock took the player half a minute)
  const sizes = new ResizeObserver(sample), known = new WeakSet();
  new MutationObserver(() => { for (const e of [document.documentElement, document.body, bar(), ...document.body?.children || []]) if (e && !known.has(e)) { known.add(e); sizes.observe(e); } }).observe(document, {childList: true, subtree: true});
}
/* in the page, before anything of it: a browser that was never here, once for each opening (the cookie names it) */
function never() {
  const [, n, mode, zoom] = /bars_case=(\d+)\.(\w+)\.(\d+)/.exec(document.cookie) || [];
  if (!n || sessionStorage.getItem('bars_case') === n) return;
  localStorage.clear(); sessionStorage.clear(); sessionStorage.setItem('bars_case', n); sessionStorage.setItem('__stage', '1');
  if (mode !== 'none') localStorage.setItem('parseh_mode', mode);
  if (+zoom) localStorage.setItem('parseh_zoom', zoom);
}
let n = 0;
export const watched = async t => { await t.page.addInitScript(never); await t.page.addInitScript(watch); };
/* opened at `c` with its late scripts held (all but `waits`, the ones the browser waits for before it draws), then let go -> what tests/lib/barrooms.mjs
   `measured` says of it.  c.again: by the browser that opened it last, with what it keeps.  c.app: the app's
   WebView, which holds the app's key and is as large as the device is held (t.turn).  then: what is done before it is measured */
export async function opened(t, url, waits, c, then) {
  const mode = c.mobile ? 'mobile' : c.touch || c.app ? 'none' : 'browser', ctx = t.page.context();
  if (!c.again) {
    if (!c.app) await ctx.clearCookies();
    await ctx.addCookies([...(c.touch || c.app ? [] : [['parseh_mode', mode]]), ['bars_case', `${++n}.${mode}.${c.zoom || 0}`]].map(([name, value]) => ({name, value, url: 'http://127.0.0.1:8000'})));
  }
  if (!c.app) await t.page.setViewportSize({width: c.width, height: 860});
  const late = {test: said => { const m = /^GET ([^?]+\.js)(\?|$)/.exec(said); return !!m && !waits.includes(m[1]); }}, h = t.holdAnswer(late);
  await t.page.goto('http://127.0.0.1:8000' + url, {waitUntil: 'commit'});
  // the page as it is drawn while they are away (its parser is still reading when the first of them is asked for)
  let drew = false;
  for (let k = 0; k < 300 && !drew; k++) { await t.drawn(); drew = await t.see(app => { __sample(); return app ? __S.length > 0 : __S.some(x => x[0] && x[2]); }, !!c.app); }      // (the app's bar comes with the last of them)
  await h.go();
  await t.move(1500);                                      // (a bar taller for a second gets its room)
  if (then) await then();
  return t.see(early => {
    __sample();
    const S = __S, b = __bar(), z = S.at(-1);
    if (!b || !z || !z[2]) return null;
    const of = S.filter(x => z[2] in x[1]).map(x => [x[0], x[1][z[2]]]), h = b.offsetHeight, fixed = getComputedStyle(b).position === 'fixed', was = b.style.minHeight;
    b.style.minHeight = '';                                // what a script holds; a sheet's own is the bar's
    const empty = fixed ? parseFloat(getComputedStyle(document.body).paddingTop) - h - (document.documentElement.classList.contains('bar-room') ? 6 : 0) : h - b.offsetHeight;
    b.style.minHeight = was;
    return {early, moved: Math.max(...of.map(x => Math.abs(x[1] - z[1][z[2]]))), empty: Math.round(empty * 10) / 10, bar: [of[0][0], h], left: [...b.querySelectorAll('[data-early]')].filter(e => e.getClientRects().length).length};
  }, drew);
}
