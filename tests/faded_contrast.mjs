// SPDX-License-Identifier: GPL-3.0-or-later
// THE FADED DRAWING STILL READS (a0.8.0 UX lane U4, finding 18's rules): page.evaluate(fadedContrast, theme) measures,
// in a theme, each text run under a [data-last-known] mark composited as drawn -- the mark's opacity over what is
// behind it -- and lists those under 4.5 : 1 where the text unfaded is the page's ink (7 : 1 or more), under 3 : 1
// for the dim lines.  Shared by tests/app_launch.mjs (the hub, Words, Settings, Devices) and tests/app_doors.mjs
// (the decks).
export const fadedContrast = theme => {
  const root = document.documentElement, was = root.getAttribute('data-theme'), bwas = document.body.getAttribute('data-theme');
  root.setAttribute('data-theme', theme);
  if (bwas !== null) document.body.setAttribute('data-theme', theme);
  const rgb = s => { const m = (s || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const v = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1}; };
  const lum = c => { const f = x => { x /= 255; return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const ratio = (f, b) => { const a = lum(f), c = lum(b); return Math.round((Math.max(a, c) + 0.05) / (Math.min(a, c) + 0.05) * 100) / 100; };
  const mix = (f, b, a) => ({r: a * f.r + (1 - a) * b.r, g: a * f.g + (1 - a) * b.g, b: a * f.b + (1 - a) * b.b});
  const bgEl = e => { for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor);
      if (c && c.a >= 0.99) return [n, c]; } return [null, {r: 255, g: 255, b: 255}]; };
  const out = {n: 0, min: 99, bad: []};
  for (const F of document.querySelectorAll('[data-last-known]')) {
    if (!F.getClientRects().length) continue;
    let op = 1;
    for (let n = F; n; n = n.parentElement) op *= +getComputedStyle(n).opacity;
    const behind = bgEl(F.parentElement)[1];
    for (const e of [F, ...F.querySelectorAll('*')]) {
      if (!e.getClientRects().length || getComputedStyle(e).visibility === 'hidden') continue;
      if (![...e.childNodes].some(t => t.nodeType === 3 && t.textContent.trim())) continue;
      const fg = rgb(getComputedStyle(e).color), [bn, bc] = bgEl(e);
      // the mark's whole drawing is laid over what is behind it at its opacity: its text, and its own backgrounds
      const inside = bn && F.contains(bn), bg = inside ? mix(bc, behind, op) : bc;
      const plain = ratio(fg, bc), drawn = ratio(mix(fg, inside ? behind : bc, op), bg);
      out.n++; out.min = Math.min(out.min, drawn);
      if (drawn < (plain >= 7 ? 4.5 : 3)) out.bad.push({text: e.textContent.trim().slice(0, 30), plain, drawn});
    }
  }
  if (was === null) root.removeAttribute('data-theme'); else root.setAttribute('data-theme', was);
  if (bwas !== null) document.body.setAttribute('data-theme', bwas);
  return out;
};
