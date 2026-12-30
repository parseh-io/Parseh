// SPDX-License-Identifier: GPL-3.0-or-later
/* What tests/bar_rooms.mjs and tests/app_bar_rooms.mjs measure a page with: from the first frame it draws, its late scripts
   held back, to the last, where the first thing under the bar is, and whether the bar holds room it does not fill. */
import { sleep } from './check.mjs';

/* in the page: every frame, how tall the bar on the screen is and where the first thing under it begins */
export function watch() {
  const S = globalThis.__S = [], vis = e => !!e && e.getClientRects().length > 0;
  const bar = globalThis.__bar = () => [...document.querySelectorAll('.parseh-bar, header.topbar, header.m-topbar, body > .dk-bar, body > header')].find(vis);
  (function f() {
    // the first thing under the bar; where the bar is not there yet, everything the page has drawn: whichever of it is the
    // first thing under the bar in the end is looked for in these
    const b = bar(), at = {}, fixed = b && getComputedStyle(b).position === 'fixed';
    const under = [...document.body?.children || [], ...document.querySelectorAll('main')].filter(e => vis(e) && e !== b && !/SCRIPT|STYLE/.test(e.tagName) && e.offsetHeight > 0 && (e.id === 'playerwrap' || e.textContent.trim() && !/fixed|absolute/.test(getComputedStyle(e).position)));      // the video, beside its text too
    for (const e of under) {
      const k = e.id || String(e.className).split(' ')[0] || e.tagName;
      if (!(k in at)) at[k] = fixed && scrollY ? parseFloat(getComputedStyle(document.body).paddingTop) : Math.round((e.getBoundingClientRect().top + scrollY) * 10) / 10;
    }
    let t = null;
    if (b) for (const e of under) if (!t && (b.compareDocumentPosition(e) & 4)) t = e;
    if (under.length) S.push([b ? b.offsetHeight : 0, at, t && (t.id || String(t.className).split(' ')[0] || t.tagName)]);
    requestAnimationFrame(f);
  })();
}
export async function measured(page, base, url, held) {
  let go;
  const free = new Promise(r => { go = r; });
  await page.route(u => u.pathname.endsWith('.js'), async r => {
    if (!held.has(new URL(r.request().url()).pathname)) await free;
    await r.continue().catch(() => {});
  });
  await page.goto(base + url, {waitUntil: 'commit'});
  for (let i = 0; i < 100 && !await page.evaluate(() => (globalThis.__S || []).length > 3).catch(() => false); i++) await sleep(40);
  const early = await page.evaluate(() => (globalThis.__S || []).length > 3).catch(() => false);
  go();
  await page.waitForLoadState('load').catch(() => {});
  // whole: the bar has been as it is for 700 ms
  for (let last = '', since = Date.now(), t = since; Date.now() - since < 700 && Date.now() - t < 15000; await sleep(60)) {
    const now = await page.evaluate(() => { const b = __bar(); return b ? b.offsetHeight + ' ' + b.querySelectorAll('*').length + (b.querySelector('[data-early]') ? Date.now() : '') : ''; }).catch(() => '');
    if (now !== last) { last = now; since = Date.now(); }
  }
  return await page.evaluate(early => {
    const S = __S, b = __bar(), z = S.at(-1);
    if (!b || !z || !z[2]) return null;
    const of = S.filter(x => z[2] in x[1]).map(x => [x[0], x[1][z[2]]]), h = b.offsetHeight, fixed = getComputedStyle(b).position === 'fixed';
    const was = b.style.minHeight;
    b.style.minHeight = '';                       // what a script holds; a sheet's own is the bar's
    const empty = fixed ? parseFloat(getComputedStyle(document.body).paddingTop) - h - (document.documentElement.classList.contains('bar-room') ? 6 : 0) : h - b.offsetHeight;
    b.style.minHeight = was;
    return {early, moved: Math.max(...of.map(x => Math.abs(x[1] - z[1][z[2]]))), empty: Math.round(empty * 10) / 10, bar: [of[0][0], h],
            left: [...b.querySelectorAll('[data-early]')].filter(e => e.getClientRects().length).length};
  }, early).catch(() => null);
}
// the scripts of a page's head that the browser waits for before it draws; every other is held back
export async function heads(base, url, cookie) {
  const r = await fetch(base + url, {headers: cookie ? {Cookie: cookie} : {}}), html = await r.text(), wait = new Set(['parseh', 'pagezoom', 'explain', 'guidelink', 'devkit', 'appbar'].map(n => `/lib/${n}.js`));      // written where the parser is
  for (const m of html.slice(0, html.search(/<\/head>/i)).matchAll(/<script([^>]*)src="([^"]+)"([^>]*)>/g))
    if (!/\b(defer|async)\b/.test(m[1] + m[3])) wait.add(new URL(m[2], base + url).pathname);
  return {ok: r.status === 200, wait};
}
// what is wrong with one measure, in words, or ''
export const wrong = g => g && (g.moved > 1 || Math.abs(g.empty) > 1 || g.left || !g.early) ?
  `${g.early ? '' : 'nothing drawn while the scripts were held, '}moved ${g.moved}, empty ${g.empty}, bar ${g.bar.join('>')}${g.left ? ', a place left' : ''}` : '';
