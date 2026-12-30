// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW WELL A TEXT READS (tests/smart/page/words-*.mjs): its contrast on what is painted behind it (WCAG), and the page in another theme. */
export const theme = async (t, name) => {
  await t.see(n => { localStorage.setItem('parseh_theme', n); document.documentElement.dataset.theme = n; document.body.dataset.theme = n; }, name);
  await t.settle();
};
/* every text under `sel` that stands below `least` : 1 -> [[its words, its contrast]] */
export const faint = (t, sel, least = 4.5) => t.see(([sel, least]) => {
  const nums = c => { const v = c.match(/[\d.]+/g).map(Number); return /^color\(srgb/.test(c) ? [v[0] * 255, v[1] * 255, v[2] * 255, v[3] ?? 1] : [v[0], v[1], v[2], v[3] ?? 1]; };
  const lum = c => { const v = c.slice(0, 3).map(x => x / 255).map(x => x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  const out = [];
  for (const top of document.querySelectorAll(sel)) for (const e of [top, ...top.querySelectorAll('*')]) {
    if (!e.getClientRects().length || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    let b = [255, 255, 255];
    for (let x = e; x; x = x.parentElement) { const c = nums(getComputedStyle(x).backgroundColor); if (c[3] === 1) { b = c; break; } }
    const f = lum(nums(getComputedStyle(e).color)), g = lum(b), r = (Math.max(f, g) + 0.05) / (Math.min(f, g) + 0.05);
    if (r < least) out.push([e.textContent.trim().slice(0, 40), Math.round(r * 100) / 100]);
  }
  return out;
}, [sel, least]);
