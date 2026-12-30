// SPDX-License-Identifier: GPL-3.0-or-later
// What the tests of the speech pages do and look at.
/* the words a row shows, folded ones apart */
export const row = id => `[data-row="${id}"]`;
export const said = (t, sel) => t.see(s => { const e = document.querySelector(s); return e ? e.innerText.replace(/\s+/g, ' ').trim() : null; }, sel);
export const on = t => t.see(() => { const a = document.activeElement; return a ? [...a.attributes].filter(x => x.name.startsWith('data-')).map(x => x.name + '=' + x.value).join(' ') || a.id : ''; });
export const bar = async (t, id) => Number(await t.attr(row(id) + ' [role=progressbar]', 'aria-valuenow'));
/* every word of `sels` that is harder to read on its ground than `least`: 1 */
export const faint = (t, sels, least) => t.see(([sels, least]) => {
  const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const ground = el => { for (let e = el; e; e = e.parentElement) { const b = getComputedStyle(e).backgroundColor, m = b.match(/[\d.]+/g); if (m && (m.length < 4 || +m[3] > .9)) return b; } return 'rgb(255,255,255)'; };
  return [...document.querySelectorAll(sels)].filter(e => e.getClientRects().length && e.textContent.trim()).map(e => { const a = lum(getComputedStyle(e).color), b = lum(ground(e)); return [(Math.max(a, b) + .05) / (Math.min(a, b) + .05), e]; })
    .filter(([r]) => r < least).map(([r, e]) => `${r.toFixed(2)}:1 «${e.textContent.trim().slice(0, 40)}»`);
}, [sels, least]);
/* the next file asked for is this one: chosen as the system's own window would hand it over */
export const choosing = (t, name, bytes) => t.see(([name, bytes]) => {
  const real = HTMLInputElement.prototype.click;
  HTMLInputElement.prototype.click = function () {
    if (this.type !== 'file') return real.call(this);
    HTMLInputElement.prototype.click = real;
    const d = new DataTransfer(); d.items.add(new File([new Uint8Array(bytes).fill(112)], name, {type: 'application/zip'}));
    this.files = d.files; this.dispatchEvent(new Event('change', {bubbles: true}));
  };
}, [name, bytes]);
