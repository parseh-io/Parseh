// SPDX-License-Identifier: GPL-3.0-or-later
/* THE RULES OF docs/app-ui.md PART ONE, CHECKED ON EVERY APP PAGE (a0.7.1, fix C).

     deno run --allow-all tests/app_rules.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     RULES_FORMS=phone,tablet   RULES_ONLY=<regex on a page's name>   RULES_SHOTS=<dir>

   Through the launcher's harness (tests/lib/applaunch.mjs), the seeded tree, headless, by touch, in the five forms, on
   every page the app mode draws: the hub, the four shelves, Settings, the four add flows, a deck, the exercise form,
   the editor, a note's edit, the studio's prompt page, and the reader and the player in their edit mode.  Section 3
   says how each rule is checked; this suite is that check:

     3.7  the edges: with a notch and a gesture bar (dev.insets, CDP's safe-area override), every control a fixed or
          sticky element draws lies inside the insets.  A bar's own background may run under an inset (Android's
          edge to edge); what can be tapped or read may not.
     3.1  nothing only on hover: every element of the page is sent pointerover / mouseover / -enter (what a script
          answers), and a real pointer is moved over every control (what :hover answers); no control that was not
          to be seen before may be seen after.
     3.13 TalkBack: the accessibility tree (CDP Accessibility.getFullAXTree): no control without a name and a role;
          every dialog named; the ⚙ sheet, opened, is a named dialog with the focus inside.
     3.12 size of things: Android's font scale 2 and Parseh's zoom 200 % (as much as the 320 rule lets a form have)
          at once, in light, dark and sepia: no sideways scroll, no text cut by a hidden overflow (a line clamp of
          two lines or more, a blurb's preview, is not a cut; a word kept for a screen reader is not text on the
          screen), every tap area 48 px (the walk of 3.1).
     the kit's namespace (the review's A1, tests/lib/kitmark.mjs): every rule of lib/devkit.css that names a class the
          studio also uses asks for the kit's mark (data-dkit); on every page, no element of the studio's is styled
          by a kit rule, no kit piece written by hand lacks the mark, no element the kit made is styled by the
          studio's rule for the same name.

     the old sheets (the review's B5, C4, decision 1; review lane D): the ⚙ sheet is the kit's side sheet at the right
          on medium, wide and short (400-480 px; half the width sideways), the bottom sheet on narrow, and ends with
          *Explain the buttons* beside the guide, which turns lib/explain.js's mode on under a band that back ends;
          the reader's contents is walked as the kit's sheets are (a named dialog, the focus inside, every target
          48 px), with the play controls gone while it is open and back closing it.

     the one app bar (the review's lane C, B1-B4, G1; the owner's decision 1): on EVERY app page (the hub, the shelves, a
          channel, Review later, the licences, Settings and each of its sections, four readers, the player, two
          documents, a deck, studying, cramming, the add flows, the prompt page, the editor, a note's edit): one
          .dk-bar, its controls in ONE row, with ← (the hub: the brand); every h1 to be seen holds its words
          (scrollWidth <= clientWidth) and the page lays out at the form's own width (innerWidth, no sideways scroll).

   A finding in a file this suite's lane does not own, not yet mended by its lane, is listed in OWED below with the
   file and the lane: it is said on every run and does not fail it; an OWED entry nothing matches any more is said
   too, to be dropped.

   THE FIVE FORMS AT ONCE (a0.8.0 F1).  Each form is a page of its own, in a context of its own, on the one device's
   server and browser, and nothing one form does is seen by another (its insets and its font scale are set on its
   own page, its zoom and theme are in its own context's storage).  One after another they took about 17 minutes,
   past the 15 the release's loop gives a suite (docs/releasing.md, step 1); side by side they take about three and a
   half (212 s alone on the owner's computer, 2026-12-06: each form 204 s, as it took alone, with every check kept).  Each form's lines are kept and printed together when it ends, in the order of the forms, so the log reads
   as it did.  RULES_PARALLEL=1 runs them one after another again. */
import { AsyncLocalStorage } from 'node:async_hooks';
import { startDevice, settle, FORMS } from './lib/applaunch.mjs';
import { cssProblems, walkScript } from './lib/kitmark.mjs';
import { checks, sleep, still } from './lib/check.mjs';

const env = k => Deno.env.get(k) || '';
const FORM_LIST = (env('RULES_FORMS') || Object.keys(FORMS).join(',')).split(',');
const ONLY = env('RULES_ONLY') ? new RegExp(env('RULES_ONLY')) : null;
// the toolbox's soft checks, quiet: each verdict is said in its form's own buffer (the forms run side by side)
const T = checks('app_rules', {quiet: true});
const owedHits = new Map();
// the lines of the form being measured (its own buffer while the forms run side by side), else the log at once
const lines = new AsyncLocalStorage();
function say(line) { const buf = lines.getStore(); if (buf) buf.push(line); else console.log(line); }
function verdict(name, ok, detail = '') {
  say((ok ? '  ok   ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + detail : ''));
  T.check(ok, name, detail === '' ? undefined : detail);
}

/* WHAT IS OWED BY ANOTHER LANE: [rule, a regex on the page's name, a regex on the finding, who mends it]. */
const OWED = [];
function sift(rule, page, list) {
  const left = [];
  for (const f of list) {
    const o = OWED.find(([r, pg, fx]) => r === rule && pg.test(page) && fx.test(f));
    if (o) { const k = o.join(' · '); owedHits.set(k, (owedHits.get(k) || 0) + 1); }
    else left.push(f);
  }
  return left;
}

const KIT = await cssProblems();
verdict(`the kit's namespace: every rule of lib/devkit.css naming one of the studio's classes (${KIT.shared.join(' ')}) asks for the mark`,
      KIT.unmarked.length === 0, KIT.unmarked.slice(0, 12).join(' | '));

const dev = await startDevice({tree: 'seeded', headless: true,
                               run: (Deno.env.get('TMPDIR') || Deno.env.get('HOME') + '/.cache/parseh-tests-tmp') + '/a071-fixc/rules-run'});
const S = dev.seeded;

/* ---------------- the pages, and how each is brought to the state measured ---------------- */
async function waitFor(p, fn, arg, ms = 20000) { await p.waitForFunction(fn, arg, {timeout: ms}); }
// After a load, a sheet opened by prep, or a change of theme, let the browser paint the change and
// run its resize observers. Measure when the fonts and finite animations have finished drawing.
async function layoutReady(p) {
  await p.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
  await waitFor(p, () => document.fonts.status === 'loaded' && !document.getAnimations().some(
    a => a.playState === 'running' && Number.isFinite(a.effect.getComputedTiming().endTime)));
}
// a sheet, a band or a bar that moves into place after a tap (a slide, then the room made for it, then the bar shown
// again): its box and the bar's, once both have stood still -- what the checks below measure
async function placed(p, sel) {
  await layoutReady(p);
  return still(() => p.evaluate(s => [s, 'header'].map(q => { const e = document.querySelector(q);
    if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom), Math.round(r.left), Math.round(r.right)]; }), sel),
    `${sel} and the bar in their places`, {quiet: 300, ms: 10000});
}
async function editMode(p) {
  await waitFor(p, () => window.ParsehAppMedia && ParsehAppMedia.ready && document.querySelector('#am-edit'), null, 30000);
  await p.evaluate(() => document.querySelector('#am-edit').click());
  await layoutReady(p);
}
async function exerciseForm(p) {
  await waitFor(p, () => document.querySelector('#ad-add'));
  await p.evaluate(() => document.querySelector('#ad-add').click());
  await waitFor(p, () => document.querySelector('.exa-pickersheet.dk-in'));
  await sleep(300);
  await p.evaluate(() => document.querySelector('.exa-tile[data-type="flashcard:vocab"]').click());
  await waitFor(p, () => document.querySelector('.exa-sheet.dk-in'));
  await layoutReady(p);
}
// the reader's contents, opened as a finger opens it (review lane D, C4)
async function contentsOpen(p) {
  await waitFor(p, () => document.querySelector('#toc') && document.querySelector('#tocwrap'));
  // the bar's ☰ (lane C: a proxy for the page's own #toc, which the app bar hides), or #toc where it shows
  await p.locator('#ab-toc, #toc').filter({visible: true}).first().tap({timeout: 6000});
  await waitFor(p, () => !document.querySelector('#tocwrap').hidden);
  await layoutReady(p);
}
async function contentsAfter(p, where) {
  const st = await p.evaluate(() => {
    const dock = document.querySelector('.nc-dock');
    return {open: !document.querySelector('#tocwrap').hidden, dock: dock ? getComputedStyle(dock).display : 'absent'};
  });
  verdict(`${where}: C4 the play controls are hidden while the contents is open`, st.open && st.dock === 'none', JSON.stringify(st));
  // review mend LT5, T8: beside the contents (every form but narrow) the reading column narrows: no line under it
  const side = await p.evaluate(sideBeside('#tocpanel'));
  verdict(`${where}: decision 5 the column narrows beside the contents (every form but narrow)`, side.ok, JSON.stringify(side));
  const back = await p.evaluate(() => window.ParsehPage.onBack());
  await sleep(400);
  const shut = await p.evaluate(() => ({hidden: document.querySelector('#tocwrap').hidden, focus: (document.activeElement || {}).id || (document.activeElement || {}).tagName}));
  verdict(`${where}: C4 back closes the contents`, back === true && shut.hidden, JSON.stringify({back, shut}));
  // review mend LT1: and gives the focus back to ☰, not to <body>
  verdict(`${where}: LT1 the focus goes back to ☰ when the contents closes`, shut.focus === 'ab-toc', JSON.stringify(shut));
}
/* the ⚙ sheet's place (B5) and its last row (decision 1), measured with it open */
const gearPlace = `(() => {
  const pn = [...document.querySelectorAll('.pg-panel')].find(e => !e.hidden && e.getClientRects().length);
  if (!pn) return null;
  const r = pn.getBoundingClientRect();
  const foot = pn.querySelector('.pg-foot');
  const kids = foot ? [...foot.children].filter(e => !e.hidden) : [];
  const last = kids[kids.length - 1];
  return {form: document.documentElement.dataset.form, sheet: pn.classList.contains('pg-sheet'), W: innerWidth, H: innerHeight,
          l: Math.round(r.left), r: Math.round(innerWidth - r.right), t: Math.round(r.top), b: Math.round(innerHeight - r.bottom),
          w: Math.round(r.width), explain: !!(last && last.classList.contains('pg-explain') && last.textContent.trim() === 'Explain the buttons'),
          guideBefore: !!(last && last.previousElementSibling && last.previousElementSibling.classList.contains('px-guide-foot')),
          explainOn: !!window.ParsehExplain};
})()`;
function gearPlaceOk(g) {
  if (!g || !g.sheet) return false;
  if (g.form === 'narrow') return g.b <= 1 && g.l <= 1 && g.r <= 1;
  const right = g.r <= 1 && g.t <= 1 && g.b <= 1 && g.l > 0;
  if (g.form === 'short') return right && g.w <= Math.max(340, g.W / 2) + 1;
  return right && g.w >= 399 && g.w <= 481;
}
// explain the buttons, from the sheet: the mode on under a band below the bar; a tap explains; back ends both
/* a side sheet and the reading column (decision 5, review mend P1/LT4/LT5/T8): on every form but narrow no paragraph of
   main reaches under the sheet; on narrow there is nothing to narrow */
const sideBeside = sel => `(() => {
  const s = [...document.querySelectorAll(${JSON.stringify(sel)})].find(e => e.getClientRects().length && getComputedStyle(e).position === 'fixed');
  const form = document.documentElement.dataset.form;
  if (!s) return {ok: false, why: 'no sheet'};
  const left = Math.round(s.getBoundingClientRect().left);
  const under = [...document.querySelectorAll('main p, main .pass, main h2')].filter(e => { const r = e.getBoundingClientRect();
    return r.height && r.bottom > 0 && r.top < innerHeight && r.right > left + 1; }).length;
  return {form, left, under, side: document.documentElement.hasAttribute('data-dk-side'), ok: form === 'narrow' || under === 0};
})()`;
async function explainAfter(p, where) {
  if (!(await openGear(p))) { verdict(`${where}: decision 1 the ⚙ opens`, false); return; }
  const g = await p.evaluate(sideBeside('.pg-panel'));
  verdict(`${where}: decision 5 the column narrows beside the ⚙ side sheet (a phone sideways too)`, g.ok, JSON.stringify(g));
  await p.locator('.pg-panel .pg-explain').filter({visible: true}).first().tap({timeout: 6000});
  await waitFor(p, () => !!document.querySelector('.dk-band.pg-explain-band'), null, 5000).catch(() => {});   // absent: red below, with what was there
  await placed(p, '.dk-band.pg-explain-band');
  const on = await p.evaluate(() => {
    const band = document.querySelector('.dk-band.pg-explain-band'), hdr = document.querySelector('header');
    return {on: ParsehExplain.on(), band: !!band, gearShut: document.querySelector('.pg-panel').hidden,
            under: band && hdr ? Math.round(band.getBoundingClientRect().top - hdr.getBoundingClientRect().bottom) : null,
            dir: band && getComputedStyle(band).direction,
            // review integration: the same band as every other (lane E, C3): Done ✓ last, in the same words
            doneLast: !!band && band.lastElementChild.textContent.trim() === 'Done ✓'};
  });
  verdict(`${where}: decision 1 Explain the buttons closes the sheet and turns the mode on under a band below the bar`,
        on.on && on.band && on.gearShut && on.under !== null && Math.abs(on.under) <= 1 && on.dir === 'ltr' && on.doneLast, JSON.stringify(on));
  // review mend P2: the band makes its room -- the page's first lines move down under it, nothing lies under it
  const room = await p.evaluate(() => {
    window.scrollTo(0, 0);
    const band = document.querySelector('.dk-band.pg-explain-band'), r = band.getBoundingClientRect();
    const first = [...document.querySelectorAll('main h1, main h2, main p, main .pass')].find(e => e.getBoundingClientRect().height);
    return {bandBottom: Math.round(r.bottom), first: first ? Math.round(first.getBoundingClientRect().top) : null};
  });
  verdict(`${where}: P2 the band does not lie over the page's first lines`, room.first !== null && room.first >= room.bandBottom - 1, JSON.stringify(room));
  await p.locator('#ab-toc, #toc').filter({visible: true}).first().tap({timeout: 6000});
  // the tip shown or the contents opened (a tip fades away again: not waited out by layoutReady)
  try { await waitFor(p, () => !!(document.querySelector('.px-tip') || {}).textContent || !document.querySelector('#tocwrap').hidden, null, 5000); }
  catch (_) { /* neither in 5 s: the verdict below is the red, and says what was there */ }
  const said = await p.evaluate(() => ({tip: (document.querySelector('.px-tip') || {}).textContent || '',
                                        toc: document.querySelector('#tocwrap').hidden}));
  verdict(`${where}: decision 1 a tap on ☰ says what it does instead of opening the contents`, !!said.tip && said.toc, JSON.stringify(said));
  const back = await p.evaluate(() => window.ParsehPage.onBack());
  await sleep(400);
  const off = await p.evaluate(() => ({on: ParsehExplain.on(), band: !!document.querySelector('.dk-band.pg-explain-band')}));
  verdict(`${where}: decision 1 back ends the mode and takes the band away`, back === true && !off.on && !off.band, JSON.stringify(off));
}
/* review mend T1: studying sideways, nothing of the answer's rail lies under the bar (every button can be tapped) */
async function studyAfter(p, where) {
  const hid = await p.evaluate(() => [...document.querySelectorAll('.dk-answerbar button, #cram-actions button')].filter(e => e.getClientRects().length)
    .map(e => { const r = e.getBoundingClientRect(); const at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return at && (at === e || e.contains(at)) ? null : e.textContent.trim() + ' under ' + (at ? at.className : 'nothing'); }).filter(Boolean));
  verdict(`${where}: T1 every button of the answer can be tapped (none under the bar)`, hid.length === 0, hid.join(' | '));
}
async function makeNote(p) {
  await p.goto(dev.base + S.readers.en, {timeout: 60000});
  await editMode(p);
  await waitFor(p, () => document.querySelectorAll('.gap .plus').length > 2);
  await p.evaluate(() => [...document.querySelectorAll('.gap .plus')][2].click());
  await waitFor(p, () => /\/notes\/doc\/[^/]+\/edit$/.test(location.pathname), null, 30000);
  await layoutReady(p);
  return new URL(p.url()).pathname;
}
const EN = S.decks.en, [, docEn] = S.docs;
const deck = `/exercises/deck/${EN.folder}/${EN.slug}/`;
async function openForLayout(p, path, quiet) {
  await p.goto(dev.base + path, {timeout: 60000});
  await settle(p, quiet);
  // The seeded deck, its due card and a Settings section have controls drawn only after their data arrives.
  if (path === deck) await p.locator('#ad-rows > li[data-id]').first().waitFor({timeout: 5000});
  if (path === deck + 'study') await p.locator('#study-stage .exercise').first().waitFor({timeout: 5000});
  if (path.startsWith('/m/settings/')) await waitFor(p, () => {
    const settings = window.__appSettings;
    return settings && settings.ready && (!settings.open || document.querySelector('.as-open .as-body > *'));
  }, null, 5000);
}
let STATES = [
  {name: 'the hub', path: '/'},
  {name: 'the books', path: '/m/books/'},
  {name: 'the videos', path: '/m/videos/'},
  {name: 'the decks', path: '/exercises/'},
  {name: 'the documents', path: '/studio/'},
  {name: 'the words', path: '/words/'},
  {name: 'Settings', path: '/m/settings/'},
  {name: 'add a book', path: '/m/books/add/'},
  {name: 'add a video', path: '/m/videos/add/'},
  {name: 'add a document', path: '/m/docs/add/'},
  {name: 'add exercises', path: '/m/decks/add/'},
  {name: 'a deck', path: deck},
  {name: 'the exercise form', path: deck, prep: exerciseForm, sheet: '.exa-sheet.dk-in'},
  {name: 'the editor', path: `/studio/doc/${docEn.id}/edit`},
  {name: "a note's edit", path: null},
  {name: 'the prompt page', path: '/studio/prompt'},
  {name: 'the reader, editing', path: S.readers.en, prep: editMode},
  {name: 'the reader, Persian', path: S.readers.fa, after: explainAfter},
  {name: 'the reader, its contents', path: S.readers.en, prep: contentsOpen, sheet: '#tocpanel', after: contentsAfter},
  {name: 'the player, editing', path: `/youtube/v/${S.video}/`, prep: editMode},
  // review mend: the study card (LT6, T1), the player while reading (P12), the page an app does not have (P8)
  {name: 'studying', path: deck + 'study', after: studyAfter},
  {name: 'the player', path: `/youtube/v/${S.video}/`},
  {name: 'Not on this device', path: S.unbuilt + '/'},
];
if (ONLY) STATES = STATES.filter(s => ONLY.test(s.name));

/* ---------------- what is measured, in the page ---------------- */
const CONTROLS = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=checkbox],' +
                 '[role=switch],[role=tab],[role=menuitem],[role=radio],[tabindex]:not([tabindex="-1"])';
// every control to be seen now, each given a number the first time (so "new" can be told from "moved")
const seenControls = `(() => {
  const sel = ${JSON.stringify(CONTROLS)};
  window.__rulesN = window.__rulesN || 0;
  const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || +cs.opacity === 0) continue;
    if (r.bottom <= 0 || r.right <= 0 || r.top >= innerHeight || r.left >= innerWidth) continue;
    if (!el.dataset.rulesN) el.dataset.rulesN = String(++window.__rulesN);
    out.push(el.dataset.rulesN);
  }
  return out;
})()`;
const describe = `function (el) {
  const t = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('title') || '').trim().replace(/\\s+/g, ' ').slice(0, 30);
  return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
         (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.') : '') +
         (t ? ' «' + t + '»' : '');
}`;
function insetsWalk(ins) {
  return `(() => {
    const ins = ${JSON.stringify(ins)}, W = innerWidth, H = innerHeight, d = ${describe};
    const out = [];
    const fixed = [...document.querySelectorAll('body *')].filter(e => { const p = getComputedStyle(e).position; return p === 'fixed' || p === 'sticky'; });
    const done = new Set();
    for (const f of fixed) {
      for (const c of [f, ...f.querySelectorAll(${JSON.stringify(CONTROLS)})]) {
        if (done.has(c) || !c.matches(${JSON.stringify(CONTROLS)})) continue;
        done.add(c);
        const r = c.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        const cs = getComputedStyle(c);
        if (cs.visibility === 'hidden' || +cs.opacity === 0) continue;
        if (r.bottom <= 0 || r.right <= 0 || r.top >= H || r.left >= W) continue;            // out of sight (a drawer shut)
        // inside a box that scrolls: what is seen of it
        let s = c.parentElement, clipped = false;
        while (s && s !== document.body) {
          const o = getComputedStyle(s);
          if (/(auto|scroll|hidden|clip)/.test(o.overflowX + o.overflowY)) {
            const b = s.getBoundingClientRect();
            if (r.bottom <= b.top + 1 || r.top >= b.bottom - 1 || r.right <= b.left + 1 || r.left >= b.right - 1) { clipped = true; break; }
          }
          s = s.parentElement;
        }
        if (clipped) continue;
        // a row of a list that scrolls (a sheet's body) is brought clear of an edge by scrolling it: only its sides count
        let sc = c.parentElement, scrolls = false;
        while (sc && sc !== f.parentElement) {
          const o = getComputedStyle(sc);
          if (/(auto|scroll)/.test(o.overflowY) && sc.scrollHeight > sc.clientHeight + 1) { scrolls = true; break; }
          sc = sc.parentElement;
        }
        const bad = [];
        if (!scrolls && r.top < ins.top - 0.5) bad.push('top ' + Math.round(r.top));
        if (!scrolls && r.bottom > H - ins.bottom + 0.5) bad.push('bottom ' + Math.round(H - r.bottom));
        if (r.left < ins.left - 0.5) bad.push('left ' + Math.round(r.left));
        if (r.right > W - ins.right + 0.5) bad.push('right ' + Math.round(W - r.right));
        if (bad.length) out.push(d(c) + ' [' + bad.join(', ') + ']');
      }
    }
    return out;
  })()`;
}
function hoverScript(phase) {
  // phase 'in': every element of the page told a pointer came over it; 'out': told it went away again
  return `(() => {
    const els = [...document.querySelectorAll('body *')];
    const opt = {bubbles: false, cancelable: true, composed: true, pointerType: 'mouse', isPrimary: true};
    for (const e of els) {
      try {
        if (${JSON.stringify(phase)} === 'in') {
          e.dispatchEvent(new PointerEvent('pointerover', Object.assign({}, opt, {bubbles: true})));
          e.dispatchEvent(new PointerEvent('pointerenter', opt));
          e.dispatchEvent(new MouseEvent('mouseover', {bubbles: true, cancelable: true}));
          e.dispatchEvent(new MouseEvent('mouseenter', {bubbles: false}));
        } else {
          e.dispatchEvent(new PointerEvent('pointerout', Object.assign({}, opt, {bubbles: true})));
          e.dispatchEvent(new PointerEvent('pointerleave', opt));
          e.dispatchEvent(new MouseEvent('mouseout', {bubbles: true, cancelable: true}));
          e.dispatchEvent(new MouseEvent('mouseleave', {bubbles: false}));
        }
      } catch (_) {}
    }
    return els.length;
  })()`;
}
const nameOfNew = ids => `(() => { const d = ${describe}; return ${JSON.stringify(ids)}.map(n => { const e = document.querySelector('[data-rules-n="' + n + '"]'); return e ? d(e) : n; }); })()`;
function smallTargets() {
  return `(() => {
    const d = ${describe};
    const out = [];
    for (const el of document.querySelectorAll(${JSON.stringify(CONTROLS)})) {
      const cs = getComputedStyle(el);
      if (!el.getClientRects().length || cs.visibility === 'hidden') continue;
      let box = el.getBoundingClientRect();
      if (box.bottom <= 0 || box.right <= 0 || box.top >= innerHeight || box.left >= innerWidth) continue;
      // links inside running text are exempt (3.1)
      if (el.tagName === 'A' && el.parentElement.closest('p,li,dd,td,.sheet') &&
          el.parentElement.textContent.trim().length > el.textContent.trim().length + 20) continue;
      // a control inside a label: the label's box is its tap area
      const lab = el.closest('label');
      if (lab && (el.type === 'checkbox' || el.type === 'radio')) box = lab.getBoundingClientRect();
      if (box.width < 47.5 || box.height < 47.5) out.push(d(el) + ' ' + Math.round(box.width) + 'x' + Math.round(box.height));
    }
    return out;
  })()`;
}
const cutText = `(() => {
  const d = ${describe};
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!el.getClientRects().length) continue;
    const cs = getComputedStyle(el);
    if (!/(hidden|clip)/.test(cs.overflowX) && cs.textOverflow !== 'ellipsis' && !(+cs.webkitLineClamp > 0)) continue;
    // text of its own, not only in children
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) ||
                (el.children.length === 1 && el.children[0].children.length === 0 && el.textContent.trim());
    if (!own) continue;
    const r = el.getBoundingClientRect();
    if (r.bottom <= 0 || r.top >= innerHeight || !r.width) continue;
    // a word kept for a screen reader only (1 px, clipped) is not text on the screen
    if (el.clientWidth <= 2 || el.clientHeight <= 2) continue;
    // a teaser held to a few lines (a blurb under a title, a line clamp of 2 or more) is a preview, not a cut title
    if (+cs.webkitLineClamp >= 2) continue;
    if (el.scrollWidth > el.clientWidth + 1)
      out.push(d(el) + ' ' + el.scrollWidth + '>' + el.clientWidth);
  }
  return out;
})()`;
const sideways = () => document.scrollingElement.scrollWidth - innerWidth;

/* ---------------- TalkBack: the accessibility tree ---------------- */
const NAMED = new Set(['button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'menuitem', 'menuitemcheckbox', 'menuitemradio',
                       'textbox', 'searchbox', 'combobox', 'slider', 'spinbutton', 'listbox', 'option', 'dialog', 'alertdialog']);
async function axWalk(p) {
  const {nodes} = await p.cdp.send('Accessibility.getFullAXTree');
  const out = [];
  for (const n of nodes) {
    if (n.ignored) continue;
    const role = n.role && n.role.value;
    if (!NAMED.has(role)) continue;
    const name = (n.name && n.name.value || '').trim();
    if (name) continue;
    const hidden = (n.properties || []).some(x => x.name === 'hidden' && x.value && x.value.value);
    if (hidden) continue;
    let what = role;
    try {
      const {node} = await p.cdp.send('DOM.describeNode', {backendNodeId: n.backendDOMNodeId});
      const a = {}; for (let i = 0; i < (node.attributes || []).length; i += 2) a[node.attributes[i]] = node.attributes[i + 1];
      what = role + ' ' + node.localName + (a.id ? '#' + a.id : '') + (a.class ? '.' + a.class.split(/\s+/).slice(0, 2).join('.') : '');
    } catch (_) {}
    out.push(what);
  }
  return [...new Set(out)];
}
async function openGear(p) {
  const g = p.locator('[data-parseh-gear]').filter({visible: true}).first();
  if (!(await g.count())) return false;
  try { await g.tap({timeout: 4000}); } catch (_) { return false; }
  await placed(p, '.pg-panel');
  return true;
}
const openDialog = `(() => {
  const d = [...document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]')].filter(e => {
    const r = e.getBoundingClientRect(); return r.width && r.height && getComputedStyle(e).visibility !== 'hidden' &&
      r.right > 0 && r.left < innerWidth && r.bottom > 0 && r.top < innerHeight; });
  const top = d[d.length - 1];
  if (!top) return null;
  const lab = top.getAttribute('aria-label') || (document.getElementById(top.getAttribute('aria-labelledby') || '') || {}).textContent || '';
  return {n: d.length, name: lab.trim(), focusIn: top.contains(document.activeElement), cls: top.className};
})()`;

/* ---------------- the one app bar and every page's h1 (the review's lane C) ---------------- */
let BAR_PAGES = null;
async function barPages(p) {
  if (BAR_PAGES) return BAR_PAGES;
  const [dfa, den] = S.docs;
  await p.goto(dev.base + '/m/videos/', {timeout: 60000}); await settle(p, 800);
  const channel = await p.evaluate(() => { const a = document.querySelector('a.m-chancard, .m-shelf a[href^="/m/videos/"]');
    return a ? new URL(a.href).pathname : null; });
  BAR_PAGES = [
    ['the hub', '/'], ['the books', '/m/books/'], ['the videos', '/m/videos/'], ['a channel', channel],
    ['the decks', '/exercises/'], ['the documents', '/studio/'], ['the words', '/words/'], ['Review later', '/later/'], ['the licences', '/licences/'],
    // the Words door's other pages (a0.8.0 UX review, finding 1): every language, a pair, a word, studying a pair
    ['the words, every language', '/words/?all'], ['a pair of words', '/words/it-en/'], ['a word', '/words/it-en/word/cane'],
    ['studying words', '/words/it-en/study'],
    // a0.8.4: Your words, a page of the pair (the look's review found it with the computer's bar, no way back)
    ['Your words', '/words/it-en/list'],
    ['Settings', '/m/settings/'],
    ...['devices', 'jobs', 'holds', 'backups', 'reading', 'languages', 'prompts', 'about'].map(x => ['Settings · ' + x, `/m/settings/${x}/`]),
    ...['fa', 'en', 'ja', 'ar'].map(l => ['a reader (' + l + ')', S.readers[l]]),
    ['the player', `/youtube/v/${S.video}/`], ['a Persian document', `/studio/doc/${dfa.id}`], ['a document', `/studio/doc/${den.id}`],
    ['a deck', deck], ['studying', deck + 'study'], ['cramming', deck + 'cram'],
    ['add a book', '/m/books/add/'], ['add a video', '/m/videos/add/'], ['add a document', '/m/docs/add/'],
    ['add exercises', '/m/decks/add/'], ['the prompt page', '/studio/prompt'],
    ['the Persian editor', `/studio/doc/${dfa.id}/edit`], ['the editor', `/studio/doc/${den.id}/edit`],
    ["a note's edit", NOTE_PATH], ['Not on this device', S.unbuilt + '/']].filter(x => x[1]);
  return BAR_PAGES;
}
let NOTE_PATH = null;
const barScript = `(() => {
  /* a heading kept for a screen reader only (1 px, clipped: Settings' list heading on two panes, docs/app-ui.md
     "the list's own heading kept for a screen reader") is not on the screen: neither said twice (P7) nor cut (h1) */
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    const srOnly = r.width <= 1 && r.height <= 1 && (cs.clipPath === 'inset(50%)' || /rect\\(0px,? 0px,? 0px,? 0px\\)/.test(cs.clip));
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !srOnly; };
  const bars = [...document.querySelectorAll('.dk-bar')].filter(vis);
  const b = bars[0];
  const out = {n: bars.length, iw: innerWidth, sw: document.scrollingElement.scrollWidth};
  if (b) {
    const ctl = [...b.querySelectorAll('a[href],button')].filter(vis);
    const tops = ctl.map(c => Math.round(c.getBoundingClientRect().top));
    const r = b.getBoundingClientRect();
    out.rows = new Set(tops).size; out.h = Math.round(r.height); out.w = Math.round(r.width);
    out.back = !!b.querySelector('.dk-bar-back') && vis(b.querySelector('.dk-bar-back'));
    out.backName = (b.querySelector('.dk-bar-back') || {getAttribute: () => ''}).getAttribute('aria-label');
    out.brand = !!b.querySelector('.dk-bar-brand');
    out.over = ctl.filter(c => { const q = c.getBoundingClientRect(); return q.right > innerWidth + 0.5 || q.left < -0.5; }).length;
    out.names = ctl.map(c => (c.getAttribute('aria-label') || c.textContent.trim()).slice(0, 24));
    // review mend P7: the bar's title shown while the page's own heading says the same words on the screen
    const tt = b.querySelector('.dk-bar-title');
    const said = tt && vis(tt) && getComputedStyle(tt).visibility !== 'hidden' ? tt.textContent.trim() : '';
    // (a preview of the document being written is its content, not the page's heading: the editor's .preview-pane)
    out.twice = said ? [...document.querySelectorAll('h1, h2')].filter(h => !b.contains(h) && !h.closest('.preview-pane') && vis(h) && h.textContent.trim() === said)
      .filter(h => { const q = h.getBoundingClientRect(); return q.top >= r.bottom - 1 && q.top < innerHeight; }).map(h => h.tagName + ' ' + said) : [];
    out.gear = !!b.querySelector('.dk-bar-gear') && vis(b.querySelector('.dk-bar-gear'));
  }
  /* a0.8.0 UX review, finding 1 (the owner's decision 1): no page's own Parseh bar (the logo, the theme button) under
     the app's, and no second way back (the study head's ‹) beside the bar's ← */
  out.own = [...document.querySelectorAll('body > .parseh-bar, body > header.m-topbar, body > header.topbar, [data-parseh-theme], .m-home, a.hublink')]
    .filter(e => vis(e) && !(b && b.contains(e))).map(e => e.tagName + '.' + (e.className || '').toString().trim().split(/ +/).join('.'));
  out.backs = [...document.querySelectorAll('.dk-back, .m-back')].filter(e => vis(e) && !(b && b.contains(e)))
    .map(e => e.textContent.trim().slice(0, 20));
  out.title = b && b.querySelector('.dk-bar-title') ? b.querySelector('.dk-bar-title').textContent.trim() : '';
  out.titleShown = !!(b && b.querySelector('.dk-bar-title') && vis(b.querySelector('.dk-bar-title')));
  // review mend P4, T5: no control of the page in a strip of its own under the bar (the player's ⛶)
  out.full = [...document.querySelectorAll('.m-vfull')].filter(vis).filter(e => !e.closest('.dk-bar')).length;
  out.h1 = [...document.querySelectorAll('h1')].filter(vis).map(h => ({t: h.textContent.trim().slice(0, 30), sw: h.scrollWidth, cw: h.clientWidth}))
    .filter(h => h.sw > h.cw + 1);
  return out;
})()`;
async function barWalk(p, form) {
  const W = FORMS[form].w;
  for (const [name, path] of await barPages(p)) {
    const where = `${form} · ${name}`;
    try {
      await openForLayout(p, path, 1200);
      await layoutReady(p);
      const m = await p.evaluate(barScript);
      const hub = path === '/';
      verdict(`${where}: the one app bar, in one row, nothing off the edge`, m.n === 1 && m.rows === 1 && m.over === 0,
            JSON.stringify({bars: m.n, rows: m.rows, h: m.h, over: m.over, names: m.names}));
      verdict(`${where}: ${hub ? 'the brand on the hub' : '← to the parent, named for TalkBack'}`,
            hub ? m.brand && !m.back : m.back && /^Back to \S/.test(m.backName || ''), JSON.stringify({back: m.back, name: m.backName, brand: m.brand}));
      verdict(`${where}: P7 the bar's title is not said beside the page's own heading of the same words`,
            !(m.twice || []).length, JSON.stringify(m.twice));
      verdict(`${where}: P4 the player's ⛶ is in the bar's row, not a strip under it`, !m.full, String(m.full));
      verdict(`${where}: UX finding 1, no page's own Parseh bar or theme button beside the app's bar (decision 1 of 2026-12-05)`,
            !m.own.length, JSON.stringify(m.own));
      verdict(`${where}: UX finding 1, no second way back beside the bar's ← (the study head's ‹)`, !m.backs.length, JSON.stringify(m.backs));
      /* since a0.8.5 (10b9eab6, the UI review H1, lib/appbar.js) the bar names each Words page: "Words · Italian" on a
         pair only; a word's page is titled with the word itself as its page writes it (/words/it-en/word/cane:
         "cane"), studying with "Study" (cramming "Cram"), Your words with "Your words" */
      const WT = {'the words': 'Words', 'the words, every language': 'Words', 'a pair of words': 'Words · Italian',
                  'a word': 'cane', 'studying words': 'Study', 'Your words': 'Your words'}[name];
      if (WT) {
        verdict(`${where}: UX finding 1, the bar says the page's title, "${WT}", at once`, m.title === WT && m.titleShown,
              JSON.stringify({title: m.title, shown: m.titleShown}));
        verdict(`${where}: UX finding 1, the bar ends with ⚙ (the theme is its Colours)`, m.gear, JSON.stringify(m.names));
      }
      if (/^(the books|the videos|a channel|the decks|the documents|Review later|the licences|Not on this device)$/.test(name))
        verdict(`${where}: P9 the bar ends with ⚙ (decision 1)`, m.gear, JSON.stringify(m.names));
      verdict(`${where}: every h1 holds its words, and the page is the form's own width (${W} px)`,
            m.h1.length === 0 && m.iw === W && m.sw <= W + 1, JSON.stringify({h1: m.h1, innerWidth: m.iw, scrollWidth: m.sw}));
    } catch (e) { verdict(`${where}: the bar measured`, false, e.message.split('\n')[0]); }
  }
}

/* ---------------- one page in one form ---------------- */
const INSETS = {upright: {top: 32, bottom: 24, left: 0, right: 0}, sideways: {top: 0, bottom: 24, left: 32, right: 0}};
const NO_INSETS = {top: 0, bottom: 0, left: 0, right: 0};
/* what tests/lib/applaunch.mjs's dev.insets and dev.fontScale do to dev.page, done to the form's own page (the forms run
   side by side, each on a page of its own): the safe-area insets of a notch and a gesture bar (CDP), and Android's
   font scale as a WebView's text zoom (the default font sizes) */
async function insetsOn(p, form, on) {
  const ins = on ? INSETS[FORMS[form].w > FORMS[form].h ? 'sideways' : 'upright'] : NO_INSETS;
  try { await p.cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: ins}); return 'cdp'; }
  catch (e) { return 'unsupported: ' + e.message; }
}
async function fontScale(p, scale) {
  await p.cdp.send('Page.setFontSizes', {fontSizes: {standard: Math.round(16 * scale), fixed: Math.round(13 * scale)}});
}
async function load(p, st) {
  await openForLayout(p, st.path, 1500);
  if (st.prep) await st.prep(p);
  await layoutReady(p);
}
async function onePage(p, form, st) {
  const where = `${form} · ${st.name}`;
  const ins = INSETS[FORMS[form].w > FORMS[form].h ? 'sideways' : 'upright'];
  // ---- at its own size, insets on
  await p.evaluate(() => { try { localStorage.removeItem('parseh_zoom'); localStorage.removeItem('parseh_theme'); } catch (_) {} });
  await fontScale(p, 1);
  await load(p, st);
  // ---- 3.1 at the page's own size too (review mend LT6: the 48-px walk ran only at font 2 and zoom 200 %, where the
  // study card's 21-px head buttons grew past it; a person at font 1 met them small)
  const small1 = sift('3.1', st.name, await p.evaluate(smallTargets()));
  verdict(`${where}: 3.1 every tap area 48 px at font 1, zoom 100 %`, small1.length === 0, small1.join(' | '));
  const out37 = sift('3.7', st.name, await p.evaluate(insetsWalk(ins)));
  verdict(`${where}: 3.7 every control of a fixed or sticky bar inside the insets`, out37.length === 0, out37.join(' | '));
  // ---- the kit's namespace (review A1)
  const km = await p.evaluate(walkScript, {shared: KIT.shared, studio: KIT.studio});
  verdict(`${where}: no element of the studio's styled by a kit rule`, km.kitRules > 0 && km.caught.length === 0,
        km.kitRules ? km.caught.slice(0, 6).join(' | ') : 'lib/devkit.css not on the page');
  verdict(`${where}: every kit piece with a name the studio uses carries the kit's mark`, km.unmarked.length === 0, km.unmarked.slice(0, 6).join(' | '));
  verdict(`${where}: no element the kit made styled by the studio's rule of the same name`, km.reverse.length === 0, km.reverse.slice(0, 6).join(' | '));
  // ---- 3.13
  const ax = sift('3.13', st.name, await axWalk(p));
  verdict(`${where}: 3.13 every control has a role and a name`, ax.length === 0, ax.join(' | '));
  if (st.sheet) {
    const dlg = await p.evaluate(openDialog);
    verdict(`${where}: 3.13 the open sheet is a named dialog with the focus inside`, dlg && dlg.name && dlg.focusIn, JSON.stringify(dlg));
  }
  // ---- 3.1, hover
  await sleep(600);
  const before = new Set(await p.evaluate(seenControls));
  const again = new Set(await p.evaluate(seenControls));            // what comes and goes by itself is not hover's
  await p.evaluate(hoverScript('in'));
  await sleep(250);
  const ids = await p.evaluate(seenControls);
  const vp = await p.evaluate(() => [innerWidth, innerHeight]);
  // a real pointer over every control to be seen (what :hover shows): a mouse on a tablet
  const pts = await p.evaluate(sel => [...document.querySelectorAll(sel)].map(e => e.getBoundingClientRect())
    .filter(r => r.width && r.height && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth)
    .slice(0, 160).map(r => [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]), CONTROLS);
  const viaPointer = new Set();
  for (const [x, y] of pts) {
    await p.cdp.send('Input.dispatchMouseEvent', {type: 'mouseMoved', x: Math.min(x, vp[0] - 1), y: Math.min(y, vp[1] - 1)});
    for (const n of await p.evaluate(seenControls)) viaPointer.add(n);
  }
  await p.cdp.send('Input.dispatchMouseEvent', {type: 'mouseMoved', x: 1, y: vp[1] - 1});
  const fresh = [...new Set([...ids, ...viaPointer])].filter(n => !before.has(n) && !again.has(n));
  const hov = sift('3.1', st.name, fresh.length ? await p.evaluate(nameOfNew(fresh)) : []);
  verdict(`${where}: 3.1 a hover shows no control a finger would not see`, hov.length === 0, hov.join(' | '));
  await p.evaluate(hoverScript('out'));
  // ---- the ⚙ sheet: a named dialog, the focus inside, its own controls named
  if (!st.sheet && await openGear(p)) {
    const dlg = await p.evaluate(openDialog);
    verdict(`${where}: 3.13 the ⚙ sheet is a named dialog with the focus inside`, dlg && dlg.name && dlg.focusIn, JSON.stringify(dlg));
    const ax2 = sift('3.13', st.name, await axWalk(p));
    verdict(`${where}: 3.13 with the ⚙ sheet open every control has a name`, ax2.length === 0, ax2.join(' | '));
    const o2 = sift('3.7', st.name, await p.evaluate(insetsWalk(ins)));
    verdict(`${where}: 3.7 the ⚙ sheet's controls inside the insets`, o2.length === 0, o2.join(' | '));
    const g = await p.evaluate(gearPlace);
    verdict(`${where}: B5 the ⚙ sheet is the side sheet at the right (medium, wide, short), the bottom sheet on narrow`,
          gearPlaceOk(g), JSON.stringify(g));
    if (g && g.explainOn)
      verdict(`${where}: decision 1 the ⚙ sheet ends with Explain the buttons, beside the guide`, g.explain && g.guideBefore, JSON.stringify(g));
  }
  // ---- what this page's own state asks besides (review lane D)
  if (st.after) {
    if (!st.sheet) await load(p, st);
    await st.after(p, where);
  }
  // ---- 3.12: font scale 2 and zoom 200 % at once, in the three themes
  await p.evaluate(() => { try { localStorage.setItem('parseh_zoom', '200'); } catch (_) {} });
  await fontScale(p, 2);
  await load(p, st);
  const zoom = await p.evaluate(() => window.ParsehZoom && ParsehZoom.shown ? ParsehZoom.shown() : (getComputedStyle(document.documentElement).zoom || '1'));
  for (const theme of ['light', 'dark', 'sepia']) {
    await p.evaluate(t => { try { localStorage.setItem('parseh_theme', t); } catch (_) {}
      document.documentElement.setAttribute('data-theme', t); }, theme);
    await layoutReady(p);
    const W = `${where} [font 2, zoom ${zoom}, ${theme}]`;
    const side = await p.evaluate(sideways);
    verdict(`${W}: 3.12 no sideways scroll`, side <= 1, side + ' px');
    const cut = sift('3.12', st.name, await p.evaluate(cutText));
    verdict(`${W}: 3.12 no text cut by a hidden overflow`, cut.length === 0, cut.join(' | '));
    const small = sift('3.1', st.name, await p.evaluate(smallTargets()));
    verdict(`${W}: 3.12 every tap area still 48 px`, small.length === 0, small.join(' | '));
    if (theme === 'light' && env('RULES_SHOTS')) {
      await Deno.mkdir(env('RULES_SHOTS'), {recursive: true});
      await p.screenshot({path: `${env('RULES_SHOTS')}/${form}--${st.name.replace(/[^a-z0-9]+/gi, '-')}--big.png`});
    }
  }
  await p.evaluate(() => { try { localStorage.removeItem('parseh_zoom'); localStorage.removeItem('parseh_theme'); } catch (_) {} });
  await fontScale(p, 1);
}

try {
  {
    const p = await dev.newPage('phone');
    const note = await makeNote(p);
    const n = STATES.find(s => s.name === "a note's edit");
    if (n) n.path = note;
    NOTE_PATH = note;
    await p.context().close();
  }
  async function oneForm(form) {
    say('\n' + FORMS[form].label + ' (' + FORMS[form].w + 'x' + FORMS[form].h + ')');
    const p = await dev.newPage(form);
    try {
      const how = await insetsOn(p, form, true);
      verdict(`${form}: the insets are given to the page (CDP)`, how === 'cdp', how);
      if (!env('RULES_NOBAR')) {
        await insetsOn(p, form, false);
        await barWalk(p, form);
        await insetsOn(p, form, true);
      }
      for (const st of STATES) {
        try { await onePage(p, form, st); }
        catch (e) { verdict(`${form} · ${st.name}: measured`, false, e.message.split('\n')[0]); }
      }
      verdict(`${form}: no error on the pages`, p.errors.length === 0, [...new Set(p.errors)].join(' | '));
    } catch (e) {
      verdict(`${form}: measured to its end`, false, e.stack || e.message);
    } finally {
      await p.context().close().catch(() => {});
    }
  }
  // the bar walk's list of pages (the channel's address) is looked up once, before the forms share it
  if (!env('RULES_NOBAR')) {
    const p = await dev.newPage('phone');
    await barPages(p);
    await p.context().close();
  }
  const width = Math.max(1, Number(env('RULES_PARALLEL')) || FORM_LIST.length);
  const bufs = FORM_LIST.map(() => []);
  const done = FORM_LIST.map(() => false);
  let next = 0, printed = 0;
  const flush = () => { while (printed < FORM_LIST.length && done[printed]) { for (const l of bufs[printed]) console.log(l); printed++; } };
  await Promise.all(Array.from({length: Math.min(width, FORM_LIST.length)}, async () => {
    while (next < FORM_LIST.length) {
      const i = next++;
      const t = Date.now();
      await lines.run(bufs[i], () => oneForm(FORM_LIST[i]));
      bufs[i].push(`  (${FORM_LIST[i]}: ${Math.round((Date.now() - t) / 1000)} s)`);
      done[i] = true;
      flush();
    }
  }));
} catch (e) {
  verdict('the suite ran to its end', false, e.stack || e.message);
} finally {
  await dev.close();
}
if (OWED.length) {
  console.log('\nowed by other lanes (said, not failed):');
  for (const o of OWED) {
    const k = o.join(' · ');
    console.log(`  ${owedHits.get(k) ? owedHits.get(k) + ' x' : 'NOT SEEN (drop it)'}  ${o[0]} ${o[1]} ${o[2]} -- ${o[3]}`);
  }
}
T.done();
