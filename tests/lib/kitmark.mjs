// SPDX-License-Identifier: GPL-3.0-or-later
/* THE KIT'S NAMESPACE (a0.7.1 review, lane A, finding A1): the device kit and the studio both name their classes dk-.
   Nine names were the two at once (dk-sheet, dk-row, ...), and the kit's .dk-sheet parked the studio's study card
   below the screen.  The kit now marks what it makes (data-dkit, lib/devkit.js) and every rule of lib/devkit.css
   that names one of the studio's classes asks for the mark (.dk-sheet:where([data-dkit])).  This module holds the
   checks, for tests/app_rules.mjs and tests/app_exercises.mjs:

     studioNames()   the dk- class names the studio's own files use (its templates, its CSS and scripts for the
                     computer: everything in markdown/app/static but the app mode's own appdeck.*, appedit.*, the
                     exercise form exform.js and latexlend.js, which build their device side with the kit)
     cssProblems()   {shared, unmarked}: the names both use, and every place lib/devkit.css names one of them
                     without the mark right after it -- a kit rule that could catch the studio's element
     walkScript(shared, studio)   a function for page.evaluate: on the page as it stands,
       caught    an element of the studio's (no mark) that a kit rule naming one of its studio classes styles
       unmarked  on a page without the studio's stylesheet: an element with one of the shared names and no mark
                 (a kit piece written by hand that forgot data-dkit, so it lost the kit's look)
       reverse   an element the kit made that a rule of the studio's stylesheet (static/app.css, static/mobile.css)
                 naming that shared class styles
     Names come from the files every run, so a name the kit takes later, or the studio takes later, is checked
     without this file changing. */

const ROOT = new URL('../../', import.meta.url);
const read = p => Deno.readTextFile(new URL(p, ROOT));
const NAME = /(?<![\w-])dk-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])/g;
const KIT_FILES = /^(appdeck|appedit|exform|latexlend)\./;

// a lookup call with a literal selector: querySelector(All), closest, matches
const LOOKUP = /\.(?:querySelectorAll|querySelector|closest|matches)\(\s*(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)/g;
export async function studioNames() {
  const out = new Set();
  const files = [];
  for await (const e of Deno.readDir(new URL('markdown/app/templates/', ROOT))) if (/\.html$/.test(e.name)) files.push('markdown/app/templates/' + e.name);
  for await (const e of Deno.readDir(new URL('markdown/app/static/', ROOT)))
    if (e.isFile && /\.(css|js)$/.test(e.name) && !KIT_FILES.test(e.name)) files.push('markdown/app/static/' + e.name);
  for (const f of files) {
    // a name only LOOKED FOR (document.querySelector(".dk-selecting"): the decks shelf asking whether the kit is
    // selecting, markdown/app/static/decks.js) is the kit's state read, not a class of the studio's own: no studio
    // element carries it, so no kit rule can reach one.  The selector strings of those calls are left out; a name
    // the studio also writes anywhere else (a class list, a template, its CSS) is still counted from there.
    let text = await read(f);
    if (/\.js$/.test(f)) text = text.replace(LOOKUP, '');
    // a name built as a prefix ("dk-state-" + x) is not a class of its own
    for (const m of text.matchAll(NAME)) if (!/-$/.test(m[0])) out.add(m[0]);
  }
  return out;
}

function stripComments(css) { return css.replace(/\/\*[\s\S]*?\*\//g, m => m.replace(/[^\n]/g, ' ')); }

export async function cssProblems() {
  const css = stripComments(await read('lib/devkit.css'));
  const studio = await studioNames();
  // the class names lib/devkit.css's selectors use (the text before each {)
  const kit = new Set();
  for (const m of css.matchAll(/([^{}]+)\{/g)) for (const c of m[1].matchAll(/\.(dk-[a-z0-9-]+)/g)) kit.add(c[1]);
  const shared = [...kit].filter(n => studio.has(n)).sort();
  const unmarked = [];
  for (const n of shared) {
    const re = new RegExp('\\.' + n + '(?![\\w-])(?!:where\\(\\[data-dkit\\]\\)|\\[data-dkit\\])', 'g');
    for (const m of css.matchAll(re)) {
      const line = css.slice(0, m.index).split('\n').length;
      unmarked.push(`lib/devkit.css:${line} .${n}`);
    }
  }
  return {shared, unmarked, studio: [...studio].sort()};
}

// for page.evaluate(walkScript, {shared, studio})
export function walkScript({shared, studio}) {
  const SH = new Set(shared), ST = new Set(studio);
  const rulesOf = test => {
    const out = [];
    const walk = list => { for (const r of list) { if (r.selectorText) out.push(r.selectorText); else if (r.cssRules) walk(r.cssRules); } };
    for (const s of document.styleSheets) {
      let path = '';
      try { path = new URL(s.href || '', location.href).pathname; } catch (_) {}
      if (!s.href || !test(path)) continue;
      try { walk(s.cssRules); } catch (_) {}
    }
    return out;
  };
  // one selector list into its selectors, each without a pseudo-element at its end (matches() refuses those)
  const parts = sel => {
    const out = []; let d = 0, cur = '';
    for (const ch of sel) {
      if (ch === '(' || ch === '[') d++; else if (ch === ')' || ch === ']') d--;
      if (ch === ',' && !d) { out.push(cur); cur = ''; } else cur += ch;
    }
    out.push(cur);
    return out.map(s => s.trim().replace(/::?(before|after|placeholder|marker|selection|backdrop|first-line|first-letter|-webkit-[a-z-]+)(\([^)]*\))?$/i, '')).filter(Boolean);
  };
  const kitRules = rulesOf(p => /\/lib\/devkit\.css$/.test(p));
  const studioRules = rulesOf(p => /\/static\/(app|mobile)\.css$/.test(p));
  const hasStudioCss = studioRules.length > 0;
  const say = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + '.' + [...e.classList].join('.');
  const matching = (e, rules, names) => {
    for (const r of rules) for (const s of parts(r)) {
      if (!names.some(n => new RegExp('\\.' + n + '(?![\\w-])').test(s))) continue;
      try { if (e.matches(s)) return s; } catch (_) {}
    }
    return '';
  };
  const caught = [], unmarked = [], reverse = [];
  for (const e of document.querySelectorAll('[class*="dk-"]')) {
    const mine = [...e.classList].filter(c => ST.has(c));
    if (!mine.length) continue;
    const marked = e.hasAttribute('data-dkit');
    if (!marked) {
      const s = matching(e, kitRules, mine);
      if (s) caught.push(say(e) + ' by ' + s);
      if (!hasStudioCss && mine.some(c => SH.has(c))) unmarked.push(say(e));
    } else {
      const sh = mine.filter(c => SH.has(c));
      const s = sh.length ? matching(e, studioRules, sh) : '';
      if (s) reverse.push(say(e) + ' by ' + s);
    }
  }
  return {caught, unmarked, reverse, kitRules: kitRules.length, studioRules: studioRules.length};
}
