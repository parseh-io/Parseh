// SPDX-License-Identifier: GPL-3.0-or-later
/* What a reader's page tests share: the gear ⚙ used as a person does (lib/gear-reader.js, lib/pagesettings.js), and a control
   found by its own words.  On a phone the sheet is two stages: an index of themes, and one theme on stage. */
export const PANEL = '.pg-panel:not([hidden])';
/* the control of `sel` that says `words`, pressed */
export async function say(t, sel, words, opts) {
  await t.see(([s, w]) => { document.querySelectorAll('[data-by-words]').forEach(e => e.removeAttribute('data-by-words'));
    const all = [...document.querySelectorAll(s)].filter(b => b.getClientRects().length), b = all.find(b => b.textContent.trim() === w) || all.find(b => b.textContent.includes(w)); if (b) b.setAttribute('data-by-words', ''); }, [sel, words]);
  await t.press('[data-by-words]', opts);
}
/* the n-th of `sel` as a selector of its own */
export async function nth(t, sel, n) { await t.see(([s, n]) => { document.querySelectorAll('[data-nth]').forEach(e => e.removeAttribute('data-nth')); document.querySelectorAll(s)[n].setAttribute('data-nth', ''); }, [sel, n]); return '[data-nth]'; }
export const stage = t => t.attr('.pg-panel', 'data-pg-stage');
export async function gear(t, group) {
  if (!await t.count(PANEL)) await t.press('[data-parseh-gear]');
  if (!group) return;
  if (await t.count('.pg-panel.pg-sheet')) {
    if (await stage(t) === group) return;
    if (await stage(t) !== 'index') await t.press('.pg-panel .pg-back');
    await t.press(`.pg-panel .pg-irow[data-pg-index="${group}"]`);
  } else { await t.see(g => { const b = document.querySelector('.pg-panel .pg-body'); b.scrollTop = Math.max(0, document.querySelector(`.pg-panel [data-pg-group="${g}"]`).offsetTop - 8); }, group); await t.settle(); }
}
export async function shut(t) { if (await t.count(PANEL)) await t.press('.pg-panel .pg-x'); }
export const row = id => `.pg-panel [data-pg-row="${id}"]`;
/* the gear open with this row's theme on stage */
export async function reach(t, id) { await gear(t); await gear(t, await t.see(s => document.querySelector(s).closest('[data-pg-group]').getAttribute('data-pg-group'), row(id))); }
export async function flip(t, id) { await reach(t, id); await t.press(row(id) + ' button.pg-switch'); }
export async function pick(t, id, label) { await reach(t, id); await t.choose(row(id) + ' select.pg-select', await t.see(([s, l]) => { const o = [...document.querySelector(s).options].find(o => o.textContent === l); if (!o) throw Error('the menu has no ' + l); return o.value; }, [row(id) + ' select.pg-select', label])); }
export const isOn = (t, id) => t.see(s => document.querySelector(s).getAttribute('aria-checked') === 'true', row(id) + ' button.pg-switch');
/* a row as it reads: its name, its sentence, why it rests */
export const said = (t, id) => t.see(s => { const r = document.querySelector(s), x = q => (r.querySelector(q) || {}).textContent || '', w = r.querySelector('.pg-why'); return {name: x('.pg-nametext'), help: x('.pg-help'), why: w && !w.hidden ? w.textContent : ''}; }, row(id));
export const groups = t => t.see(() => [...document.querySelectorAll('.pg-panel [data-pg-group]')].filter(g => !g.hidden).map(g => g.dataset.pgGroup).filter(g => g !== 'zoom'));
export const rowsOf = (t, g) => t.see(g => [...document.querySelectorAll(`.pg-panel [data-pg-group="${g}"] [data-pg-row]`)].filter(r => !r.hidden).map(r => r.dataset.pgRow), g);
export const kept = (t, k) => t.see(k => localStorage.getItem(k), k);
export const drawn = (t, ...sels) => t.see(ss => ss.map(s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length > 0)), sels);
export const NO_SOUND = [/\/timings\.json$/];                  // a book with no narration has no timings
/* a file of `n` bytes chosen in the box `sel` */
export async function handing(t, sel, name, n) { await t.see(([s, name, n]) => { const i = document.querySelector(s), d = new DataTransfer(); d.items.add(new File([new Uint8Array(n)], name)); i.files = d.files; i.dispatchEvent(new Event('change', {bubbles: true})); }, [sel, name, n]); await t.settle(); }
