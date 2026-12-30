// SPDX-License-Identifier: GPL-3.0-or-later
/* THE NOTES OF A DOCUMENT, each in a cloud on its mark (static/app.js bindFootnoteClouds, static/sheet.css): in every language,
   for its words and its direction move the marks.  Scenes: scenes/studio-notes.py. */
import { page } from '../stage.mjs';

const at = (code, more) => ({scene: 'studio/notes: a document in ' + code, open: true, refusals: [/\/media\//, /latex/], ...more});
/* the cloud of a note: shown, inside the window, on its mark */
const note = (t, i) => t.see(i => { const f = document.querySelectorAll('#sheet .fn')[i], c = f.querySelector('.fncloud'), m = f.querySelector('.fnref').getBoundingClientRect(), r = c.getBoundingClientRect(), W = document.documentElement.clientWidth;
  return {shown: getComputedStyle(c).display !== 'none' && r.height > 0, inside: r.left >= 0 && r.right <= W && r.top >= 0, onMark: m.left - 8 <= r.right && m.right + 8 >= r.left, at: [r.left, r.right, r.top, W].map(Math.round)}; }, i);
const good = n => n.shown && n.inside && n.onMark;
for (const code of ['ar', 'ca', 'de', 'en', 'es', 'fa', 'fr', 'hi', 'it', 'ja', 'tr', 'zh']) page('the notes of a document on a phone, ' + code, at(code, {form: 'mobile'}), async t => {
  t.ok(await t.sideways() <= 0, `${code}: the page is no wider than the screen`, await t.sideways());
  const n = await t.see(() => { const all = [...document.querySelectorAll('#sheet .fnref')]; all.forEach((m, i) => { m.dataset.note = i; }); return all.length; }), seen = [];
  for (let i = 0; i < n; i++) { await t.press(`#sheet .fnref[data-note="${i}"]`); seen.push(await note(t, i)); await t.blur(); }
  t.all(seen, good, `${code}: each note tapped opens on its mark, inside the screen`);
  t.ok(n > 0 && await t.sideways() <= 0, `${code}: and the page is still no wider`, [n, await t.sideways()]);
});
for (const code of ['fa', 'de', 'ja']) page('a note pointed at with a mouse, ' + code, at(code), async t => {
  await t.over('#sheet .fnref');
  const seen = await note(t, 0);
  t.ok(good(seen), `${code}: it opens on its mark, inside the window`, seen);
});
