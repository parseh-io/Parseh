// SPDX-License-Identifier: GPL-3.0-or-later
/* What a finger does in a device's edit mode (page/app-edit*.mjs), in a video and in a book. */
export const FORMS = ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways'], KINDS = ['video', 'book'];
export const DB = '.dk-dialog.dk-in', PEN = '.dk-pencil', CHUNK = '.am-chunk.dk-in', field = k => `.dk-sheet.dk-in [data-k="${k}"]`;
export const phrase = (i, j) => `#segs .seg[data-i="${i}"] .w[data-j="${j}"]`, chunk = n => `main .pass .w[data-c="${n}"]`;
export const isOn = t => t.see(() => document.documentElement.classList.contains('am-on'));
export const cloud = t => t.see(() => { const c = document.querySelector('#cloud'); return !!c && !c.hidden && c.getClientRects().length > 0; });
export const seen = (t, sel) => t.see(s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length && !e.closest('[hidden]')), sel);

/* a phrase or a chunk brought under what is pinned over the text, as a finger scrolls it, and tapped at its first line's middle */
export async function mark(t, sel) {
  await t.see(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length), of = () => e.getClientRects()[0];
    e.scrollIntoView({block: 'center', behavior: 'instant'});
    const roof = Math.max(0, ...[...document.querySelectorAll('header, #playerwrap, #vid, .dk-band')].filter(x => /fixed|sticky/.test(getComputedStyle(x).position) || x.id === 'vid').map(x => x.getBoundingClientRect()).filter(r => r.width && r.left <= of().left && r.right >= of().right).map(r => r.bottom));
    if (of().top < roof + 8) window.scrollBy({top: of().top - roof - 40, behavior: 'instant'}); }, sel);
  await t.settle(); await t.press(sel, {scroll: false});
}
/* the button of the last sheet, dialog or bar `scope` that says `label` first */
export async function button(t, label, scope = '.dk-sheet.dk-in') {
  const there = await t.see(([label, scope]) => { for (const e of document.querySelectorAll('[data-that]')) e.removeAttribute('data-that'); const box = [...document.querySelectorAll(scope)].filter(e => e.getClientRects().length).pop();
    const b = box && [...box.querySelectorAll('button')].find(b => b.getClientRects().length && b.textContent.trim().startsWith(label)); if (b) b.setAttribute('data-that', ''); return !!b || (box ? box.innerText.slice(0, 200) : 'no ' + scope); }, [label, scope]);
  if (there !== true) throw Error(`no button “${label}” in ${scope}: ${there}`);
  await t.press('[data-that]');
}
export async function enter(t, path) { if (path) await t.open(path); await t.see(() => scrollTo({top: 0, behavior: 'instant'})); await t.settle(); await t.press('#am-edit'); if (!await isOn(t)) throw Error('the edit mode did not turn on'); }
export async function sheet(t, sel) { await mark(t, sel); await t.press(PEN); if (!await t.shown(CHUNK)) throw Error('no sheet after the ✎ of ' + sel); }
export async function write(t, sel, words, {add = false} = {}) { await t.press(sel); await t.see(([s, add]) => { const e = document.querySelector(s); if (add) e.setSelectionRange(e.value.length, e.value.length); else e.select(); }, [sel, add]); await t.type(null, words); }
export const more = async (t, what) => { await button(t, 'More…', '.am-chunk'); await button(t, what, '.am-more'); };
export const band = async (t, what) => { await button(t, '⋯', '.dk-band'); await button(t, what, '.am-bandmore'); };
/* the book's chunk of two words or more, with a meaning, from the third on */
export const chosen = t => t.see(() => { for (const e of document.querySelectorAll('main .pass .w[data-c]')) { const n = +e.dataset.c; if (n >= 3 && rowOf(n) && rowOf(n).querySelector('.gl') && srcOf(n).en && srcOf(n).fa.split(' ').length >= 2) return n; } return null; });
export const one = async (t, kind) => kind === 'video' ? phrase(1, 1) : chunk(await chosen(t));
export const files = t => t.later('the files');
export const draft = async (t, kind = 'chunk:') => { const d = (await t.get('/__drafts/' + encodeURIComponent(kind + await t.see(() => location.pathname)))).draft; return d ? JSON.stringify(d.value) : ''; };

/* the edit mode's own controls: none under a finger's 48 px, none past the screen's edge, and the page not wider than it */
export async function fits(t, what) {
  const OWN = '#am-edit, .dk-band button, .dk-pencil, .dk-pickbar button, .am-walk button, .dk-sheet:not(.am-folded) button, .dk-sheet:not(.am-folded) input:not([type=checkbox]), .dk-sheet:not(.am-folded) select, .dk-sheet:not(.am-folded) textarea, .am-free, .gap .plus, #tocwrap .tocedit[data-kind=chapter]';
  const r = await t.see(own => { const small = [], off = []; let n = 0;
    for (const e of document.querySelectorAll(own)) { if (!e.getClientRects().length || e.closest('[hidden]') || getComputedStyle(e).visibility === 'hidden') continue; const r = e.getBoundingClientRect(), name = (e.id || e.getAttribute('aria-label') || e.textContent || e.className || e.tagName).toString().trim().slice(0, 24); n++;
      if (r.width < 47.5 || r.height < 47.5) small.push(`${name} ${Math.round(r.width)}x${Math.round(r.height)}`); if (r.left < -1 || r.right > innerWidth + 1) off.push(`${name} ${Math.round(r.left)}..${Math.round(r.right)}`); }
    return {n: n > 0, small, off, wide: document.scrollingElement.scrollWidth > innerWidth + 1}; }, OWN);
  t.eq(r, {n: true, small: [], off: [], wide: false}, what + ': every control in a finger\'s size, on the screen, and no sideways scroll');
}
