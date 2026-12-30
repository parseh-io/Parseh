// SPDX-License-Identifier: GPL-3.0-or-later
/* WHATEVER EXERCISE THE STUDY PAGE SHOWS, ANSWERED (tests/smart/page/words-*.mjs): one that has to be right is said right by "I was
   right", and one rated by hand is rated.  -> the unit it was of. */
export const current = t => t.see(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
// the one of `sel` numbered `i` whose text holds `words`, marked for the test -> how to press it
export const nth = async (t, sel, i = 0, words = '') => {
  const n = await t.see(([sel, i, words]) => { document.querySelectorAll('[data-here]').forEach(e => e.removeAttribute('data-here')); const e = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length && e.textContent.includes(words)); if (e[i]) e[i].setAttribute('data-here', ''); return e.length; }, [sel, i, words]);
  if (n <= i) throw Error(`no ${sel} says ${words}`);
  return '[data-here]';
};
// the buttons and lists under `sel` a finger cannot press in 48 px (a link of the Dictionary's too: its place is wider than its text) -> [what it says, wide, high]
export const small = (t, sel) => t.see(sel => {
  const out = [];
  for (const r of document.querySelectorAll(sel)) for (const e of r.querySelectorAll('button, a[href], select, input, textarea, summary, [role=button]')) {
    if (!e.getClientRects().length || getComputedStyle(e).visibility === 'hidden') continue;
    const box = /^(checkbox|radio)$/.test(e.type) ? e.closest('label') || e : e;
    box.scrollIntoView({block: 'center'});
    const b = box.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2;
    const on = (x, y) => { const p = document.elementFromPoint(x, y); return !!p && (p === box || box.contains(p)); };
    if ((b.width >= 47.5 || (on(x - 23, y) && on(x + 23, y))) && (b.height >= 47.5 || (on(x, y - 23) && on(x, y + 23)))) continue;
    out.push([(e.textContent || e.getAttribute('aria-label') || e.className).trim().slice(0, 30), Math.round(b.width), Math.round(b.height)]);
  }
  return out;
}, sel);
// a list grows as one goes down it: down till `sel` is on the screen and stays there
export const reach = async (t, sel) => {
  for (let i = 0; i < 40; i++) { await t.bring(sel); if (await t.see(s => { const r = document.querySelector(s).getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }, sel)) return sel; }
  throw Error('the list never ends before ' + sel);
};
// what is kept of a word: its file, or undefined of one never answered
export const learnt = async (t, pair, unit) => ((await t.later('what was learnt'))[pair] || {})[unit];
export async function answer(t, right = false) {
  const x = await current(t), S = '#study-stage ';
  if (await t.shown('#btn-show')) await t.press('#btn-show');
  else if (x.match && x.match.rows) {
    // every place filled, two words changed places: wrong
    const rows = x.match.rows, order = rows.map((_, i) => i), free = order.filter(i => !rows[i].card);
    if (free.length > 1) [order[free[0]], order[free[1]]] = [free[1], free[0]];
    for (const i of order) {
      if (await t.count(`${S}.ex-match-drop[data-answer="p${i}"] .ex-item`)) continue;
      await t.press(`${S}.ex-match-drop[data-answer="p${i}"]`);
      await t.press(`${S}.ex-cloud .ex-cloud-pick[data-pick="p${order[i]}"]`);
    }
    await t.press('#btn-check');
  } else {
    const field = ['.ex-typed-input', '.ex-translate-input', 'textarea', 'input[type=text]'];
    let typed = false;
    for (const f of field) if (!typed && await t.shown(S + f)) { await t.fill(S + f, 'xyz'); typed = true; }
    if (!typed && await t.shown(S + '.ex-option')) await t.press(S + '.ex-option');
    else if (!typed) for (let n = await t.count(S + '.ex-blank:not(:has(.ex-item))'); n > 0; n--) {
      await t.press(S + '.ex-blank:not(:has(.ex-item))');
      await t.press(S + '.ex-cloud .ex-cloud-pick');
    }
    if (await t.shown('#btn-check')) await t.press('#btn-check');
  }
  if (await t.shown('#rating-bar')) await t.press(`#rating-bar [data-rating="${right ? 'good' : 'again'}"]`);
  else if (right && await t.shown('#btn-override')) await t.press('#btn-override');
  if (await t.shown('#btn-next')) await t.press('#btn-next');
  return x.unit;
}
