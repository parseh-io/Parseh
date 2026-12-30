// SPDX-License-Identifier: GPL-3.0-or-later
/* What the page tests of the row beside a prompt share (page/glosses-row.mjs, page/glosses-prompts.mjs): the row as it is
   read, what is copied, and each page that has it, opened. */
import { page, ROOT } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
/* global rgPick, rgState, openChunk, sideShow */

export const OPTS = {scene: 'glosses-row',
  refusals: [/timings\.json/, /waveform\.json/, /film\/wave$/, /\/mt\/[^/]+\/meta\.json$/, /region\/prompt$/], storage: PLAYER.storage};      // no recording and no film; a stretch with nothing left to gloss
export const ALONE = [/\/lib\/(activity|prefs|guidelink|syncpage)\.js/, /\/__(activity|prefs)$/, /devices\/unit$/];                             // the studio on its own has none of these
/* a page test whose page has a clipboard of its own (the browser's real one is one for all its pages, and two are open at once) */
export const rowTest = (name, opts, fn) => page(name, {...OPTS, ...opts, open: undefined}, async t => {
  await t.page.addInitScript(() => { let held = ''; Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: async x => { held = String(x); }, readText: async () => held}}); });
  if (opts.at) await t.open(opts.at);
  await fn(t);
});
export const SENTINEL = 'SENTINEL — not written by the page';
export const clip = t => t.see(() => navigator.clipboard.readText());
export const setClip = (t, s = SENTINEL) => t.see(s => navigator.clipboard.writeText(s), s);
export const value = (t, sel) => t.see(s => document.querySelector(s).value, sel);
export const points = s => [...s].length;
/* the row in `scope`, as a person reads it */
export const rowOf = (t, scope) => t.see(scope => {
  const r = document.querySelector(scope + ' .llmrow'); if (!r) return null;
  const s = q => { const e = r.querySelector(q); return e ? e.textContent : null; }, on = q => { const e = r.querySelector(q); return !!e && !e.hidden && e.getClientRects().length > 0; }, z = r.querySelector('.llmrow-size');
  return {size: s('.llmrow-size'), chars: z.getAttribute('data-chars'), tokens: z.getAttribute('data-tokens'), warn: on('.llmrow-warn'), note: s('.llmrow-note'), say: s('.llmrow-say'), copy: s('.llmrow-copy'), off: r.querySelector('.llmrow-copy').disabled,
    skill: on('.llmrow-skill'), menu: on('.llmrow-menu'), hand: on('.llmrow-hand')};
}, scope);
/* the size as the row words it */
export const words = (chars, tokens) => { const round = n => n < 100 ? n : n < 1000 ? Math.round(n / 10) * 10 : Math.round(n / 100) * 100, f = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); return `about ${f(round(chars))} characters (about ${f(round(tokens))} tokens)`; };
/* the button pressed -> what is on the clipboard, which was something else */
export async function copied(t, scope) {
  await setClip(t);
  await t.press(scope + ' .llmrow-copy');
  t.has((await rowOf(t, scope)).say, /^copied/, `${scope}: the row says that it is copied`);
  return clip(t);
}
/* where the row stands: in the window, its button on top, nothing wider than its box; wide and narrow */
export async function stands(t, scope, name) {
  for (const [w, h] of [[1280, 900], [390, 844]]) {
    await t.resize(w, h);
    const r = await t.see(scope => {
      const row = document.querySelector(scope + ' .llmrow'), b = row.querySelector('.llmrow-copy'); b.scrollIntoView({block: 'center'});
      const R = row.getBoundingClientRect(), q = b.getBoundingClientRect(), hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
      return {left: R.left, right: R.right, W: innerWidth, hit: !!hit && b.contains(hit), over: row.scrollWidth > row.clientWidth + 1, wide: [...row.querySelectorAll('*')].filter(e => e.getBoundingClientRect().right > R.right + 1 && getComputedStyle(e).display !== 'none').length};
    }, scope);
    t.ok(r.left >= 0 && r.right <= r.W + .5 && r.hit && !r.over && !r.wide, `${name}, ${w} px: the row is in the window, its button on top, nothing wider than its box`, r);
  }
  await t.resize(1280, 900);
}

/* ---------------- the pages that have it */
export const CAPTIONS = '0:01\nسلام، حال شما چطور است؟\n0:05\nمن خوبم، ممنون از شما\n0:09\nامروز هوا خیلی خوب است\n';
export async function addPage(t) {
  await t.open('/youtube/add/?src=film&by=llm');
  await t.fill('#path', t.notes.lesson); await t.choose('#lang', 'fa'); await t.fill('#transcript', CAPTIONS);
}
export async function tidyPage(t) {
  await addPage(t);
  await t.press('#subedit');
  await t.see(() => { [...document.querySelectorAll('.se-btn')].find(b => /or with an LLM/.test(b.textContent)).click(); }); await t.settle();
}
export async function dialog(t) {
  await t.open(`${t.notes.base}/doc/${t.notes.doc}/edit`);
  await t.see(() => { [...document.querySelectorAll('summary')].find(s => /Exercises/.test(s.textContent)).click(); }); await t.settle();
  await t.press('#btn-exercise-prompt');
}
export const DIALOG = '.ex-prompt-modal [data-x="row"]';
export const player = async t => { await film(t); await t.open(t.notes.film); };
export const stretchOfFilm = async (t, a, b) => { for (const i of [a, b]) {
  await t.see(i => document.querySelector(`#segs .seg[data-i="${i}"]`).scrollIntoView({block: 'center'}), i); await t.settle();
  const {x, y} = await t.at(`#segs .seg[data-i="${i}"] .lab`); await t.page.mouse.click(x, y); await t.settle(); } };
export const sheet = async t => { await t.open(t.notes.reader); await t.press('#rgn'); await t.see(() => { const p = rgPick(); if (!p.get()) { p.set(0, 0); rgState(); } }); await t.settle(); };
export const askReader = async t => { await t.open(t.notes.reader); await t.see(() => { const r = document.querySelectorAll('.pass.p2 .row[data-c]')[1]; openChunk(+r.dataset.c, r); sideShow(true); }); await t.settle(); };
export async function askPlayer(t) {
  await player(t);
  const at = '#segs .seg[data-i="2"] .fa .w[data-j="0"]';
  await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), at); await t.settle();
  const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle();
  await t.press('#cloud .mkedit');
  if (!await t.shown('#cloud .eside')) await t.press('#cloud .esrc');
}
/* a caption, brought to where neither the film nor the panel covers it, and pressed */
export async function caption(t, i) {
  const sel = `#segs .seg[data-i="${i}"]`;
  const look = () => t.see(s => { const e = document.querySelector(s), r = e.getBoundingClientRect(), x = r.left + 8, y = r.top + 8, h = document.elementFromPoint(x, y); return {x, y, free: !!h && e.contains(h), h: r.height}; }, sel);
  let at;
  for (const how of ['nearest', 'center', 'end', 'over the panel']) {
    await t.see(([s, how]) => { const e = document.querySelector(s), panel = document.querySelector('#rgpanel:not([hidden])');
      if (how !== 'over the panel') e.scrollIntoView({block: how}); else scrollBy(0, e.getBoundingClientRect().top - panel.getBoundingClientRect().top + Math.min(80, e.offsetHeight + 16)); }, [sel, how]);
    await t.settle();
    if ((at = await look()).free) break;
  }
  if (!at.free) throw Error(`caption ${i} is covered wherever it is brought`);
  if (t.size.mouse) await t.page.mouse.click(at.x, at.y); else await t.page.touchscreen.tap(at.x, at.y);
  await t.settle();
}
/* a device's Reading help, a language's card open on a pair, and its translators' rows; and the app's own translator (window.ParsehApp.translator,
   tests/app_bridge.js: `say` is what it answers) */
export const withApp = async (t, say) => t.page.addInitScript({content: `window.ParsehApp = undefined; window.__parsehLauncherConfig = {deviceId: 'smart-device', version: 'launcher', headless: true, translator: ${JSON.stringify(say)}};\n` + await Deno.readTextFile(ROOT + '/tests/app_bridge.js')});
export async function onDevice(t, code, gloss) {
  await t.open('/m/settings/reading/');
  await t.see(([c, g]) => { const oth = document.querySelector('[data-other]'); if (oth) oth.open = true; document.querySelector(`[data-lang-card="${c}"]`).open = true; const s = document.querySelector(`[data-lang-card="${c}"] select[data-gloss]`); s.value = g; s.dispatchEvent(new Event('change', {bubbles: true})); }, [code, gloss]);
  await t.settle(); await t.see(c => { document.querySelector(`[data-lang-card="${c}"]`).open = true; }, code); await t.settle();
  const got = await t.see(([c, g]) => [...document.querySelectorAll(`[data-lang-card="${c}"] [data-item^="model:${c}-${g}~"]`)].map(li => ({id: li.dataset.item.split('~')[1], text: li.textContent.replace(/\s+/g, ' ').trim(), na: li.hasAttribute('data-na'), used: li.hasAttribute('data-in-use'), use: !!li.querySelector('[data-prefer]'), get: !!li.querySelector('[data-get]'), drop: !!li.querySelector('[data-drop]')})), [code, gloss]);
  return Object.assign(Object.fromEntries(got.map(r => [r.id, r])), {all: got});
}
