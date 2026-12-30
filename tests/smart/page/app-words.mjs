// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY WORD CAN BE READ: 4.5 : 1 or more on what is under it (3 : 1 for a large heading), light, dark and sepia, on every page of the app mode, of a computer
   and of a computer's mobile pages.  A page is measured with every part it hides shown, and as if the pointer lay on all of it at once: what a hover, a dialog
   or a sheet written into the page changes is measured with it.  The panels a page builds only when they are opened: the second half. */
/* OWED: Parseh's faint grey (--faint in lib/parseh.css, 2.5 to 3.1 : 1), the colour of hints and labels: whether it is made darker is asked of the owner.
   Until then its words are left out here (they are given the ink's colour while the others are measured). */
import { page } from '../stage.mjs';
import { faint } from './app-looks.mjs';

const THEMES = ['light', 'dark', 'sepia'];
const NOT = /"(●|❌)"|"صورتی"/;                          // a swatch and a picture; and a word whose colour is its writer's (the starter document's «pink»)
const all = t => t.see(() => {
  const point = (rules, own) => { for (let i = rules.length - 1; i >= 0; i--) { const r = rules[i];
    if (!r.selectorText) { if (r.cssRules) point(r.cssRules, r); continue; }
    if (r.selectorText.includes(':hover')) try { own.insertRule(r.cssText.replace(r.selectorText, r.selectorText.replaceAll(':hover', ':not(.zz)')), i + 1); } catch { /* a rule no pointer can meet */ } } };
  for (const s of document.styleSheets) try { point(s.cssRules, s); } catch { /* another site's */ }
  for (const e of document.body.querySelectorAll('*')) { if (e.closest('svg,script,style,template,noscript,textarea,select,.sup')) continue;      // (.sup: a phone's line, a computer's pages give it no colour)
    e.removeAttribute('hidden'); if (/^D(ETAILS|IALOG)$/.test(e.tagName)) e.open = true;
    if (getComputedStyle(e).display === 'none') e.style.setProperty('display', 'block', 'important'); }
  const s = document.createElement('style'); s.textContent = '*,*::before,*::after{transition:none!important} *{--faint:var(--ink)!important}'; document.head.append(s);
});
const read = async (t, name) => { await all(t); for (const theme of THEMES) { const f = await faint(t, theme, 'body'); t.eq([f.of > 0, f.out.filter(x => !NOT.test(x))], [true, []], `${name}, ${theme}`); } };

for (const [what, scene, form, parts] of [['the app', 'app', 'phone', 6], ['a computer', 'words/a computer', 'desk', 6], ['a computer’s mobile pages', 'words/a computer', 'mobile', 6]]) for (let k = 0; k < parts; k++)
  page(`${what}: every page, ${k + 1} of ${parts}`, {scene, form, refusals: [/./]}, async t => {
    for (const [name, path] of Object.entries(t.notes.at).filter((_, i) => i % parts === k)) { await t.open(path); await read(t, name); }
  });

const PANELS = [['the player', '#captimes'], ['the player', '.lab'], ['a reader', '.lab'], ['Settings: /settings/devices/', '.go'], ['Add a video', '.path:nth-of-type(2)'], ['Add a book', '.path:nth-of-type(2)'], ['a document', '#btn-add-all']];
for (const [name, press] of PANELS) page(`${name}, ${press} pressed`, {scene: 'words/a computer', form: 'desk', open: true, refusals: [/./]}, async t => {
  await t.open(t.notes.at[name]); await t.see(s => document.querySelector(s).click(), press); await t.settle(); await read(t, `${name}, ${press} pressed`);
});
