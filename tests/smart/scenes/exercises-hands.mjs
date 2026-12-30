// SPDX-License-Identifier: GPL-3.0-or-later
/* THE HANDS OF THE EXERCISE PAGES' TESTS (page/exercises-*.mjs): what a test of an exercise says again and again. */

/* The one control that says these words (whole; or what a RegExp finds), given a name of its own to press. */
export async function named(t, sel, words, id) {
  const re = words instanceof RegExp;
  const n = await t.see(([sel, words, flags, id]) => {
    const is = flags === null ? s => s === words : s => new RegExp(words, flags).test(s);
    const old = document.getElementById(id); if (old) old.removeAttribute('id');
    const all = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length && is(e.textContent.replace(/\s+/g, ' ').trim()));
    if (all.length) all[0].id = id;
    return all.length;
  }, [sel, re ? words.source : words, re ? words.flags : null, id]);
  if (!n) throw Error(`nothing in sight is ${sel} and says ${words}`);
  return '#' + id;
}
export const pressNamed = async (t, sel, words, more) => t.press(await named(t, sel, words, 'the-one'), more);

/* What is drawn and can be touched: laid out, in sight, and what a finger at its middle finds. */
export const drawn = (t, sel) => t.see(sel => {
  const el = document.querySelector(sel); if (!el) return false;
  const r = el.getBoundingClientRect(); if (!r.width || !r.height || getComputedStyle(el).visibility !== 'visible') return false;
  const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return !!at && el.contains(at);
}, sel);
export const toast = t => t.see(() => { const x = document.querySelector('#toast'); return x && !x.hidden ? x.textContent : ''; });
/* an answer pressed, by its place in the exercise's own words (data-correct): every right one, or the first wrong one */
export const answer = async (t, scope, right = true) => {
  const n = await t.see(([s, right]) => { const all = [...document.querySelectorAll(`${s} .ex-option[data-correct="${right ? 1 : 0}"]`)]; (right ? all : all.slice(0, 1)).forEach((o, i) => { o.dataset.pressIt = i; }); return right ? all.length : 1; }, [scope, right]);
  for (let i = 0; i < n; i++) await t.press(`${scope} .ex-option[data-press-it="${i}"]`);
  await t.see(() => document.querySelectorAll('[data-press-it]').forEach(o => { delete o.dataset.pressIt; }));
};
/* The page exported for a website, opened with nothing of Parseh's around it: its text alone, at an address that is no
   server's.  Gone to by a link pressed: a script that sends the page away may lose its own answer. */
export async function exported(t, path) {
  await t.open('/lib/devkit.css');
  await t.see(async path => { const a = document.createElement('a'); a.id = 'to-the-file'; a.textContent = 'the file'; a.style.cssText = 'position:fixed;top:0;left:0;padding:20px;background:#fff';
    a.href = URL.createObjectURL(new Blob([await (await fetch(path)).arrayBuffer()], {type: 'text/html'})); document.body.append(a); }, path);
  await t.press('#to-the-file');
  await t.settle();
  t.asked.length = 0;
}
