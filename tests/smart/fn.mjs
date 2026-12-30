// SPDX-License-Identifier: GPL-3.0-or-later
/* A FUNCTION OF THE PAGES' SCRIPTS, CALLED (kind A, JavaScript; a0.8.8): in deno, with no page and no browser.
   Internal: under tests/, which no release carries.

     import { fn, script } from '../fn.mjs';
     const W = script('lib/words.js').ParsehWords;       // a script of the pages read as the page reads it
     fn('the interval said', t => { t.eq(W.span(90), '1h', 'an hour and a half'); });

   script(file, {document, ...}) runs the file with a window that has what is given and nothing else: a script that
   needs a real document when it is only being read belongs in a page test (kind B).  Its Date and its timers are this
   module's clock: t.move(ms).  The checks are the page tests' own (stage.mjs checker). */
import { checker, put, ROOT } from './stage.mjs';
export const broken = {faults: []};                            // prove.py's, for the reading of the file that follows
export const FNS = [];
export const current = {file: ''};
export function fn(name, f) { FNS.push({name, fn: f, file: current.file}); }

const START = Date.parse('2026-01-15T09:00:00Z');
export const clock = {now: START, due: [], n: 0,
  move(ms) { const end = this.now + ms;
    for (;;) { const d = this.due.filter(x => x.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0]; if (!d) break;
      this.now = Math.max(this.now, d.at); if (d.every) d.at += d.every; else this.due.splice(this.due.indexOf(d), 1); d.f(); }
    this.now = end; }};
const later = (f, ms, every) => { clock.due.push({f, at: clock.now + Math.max(0, +ms || 0), id: ++clock.n, every: every ? Math.max(1, +ms || 1) : 0}); return clock.n; };
const RealDate = Date;
class SmartDate extends RealDate { constructor(...a) { a.length ? super(...a) : super(clock.now); } static now() { return clock.now; } }

/* a page with nothing on it: enough for a script to be read.  An element that is not there takes any word said to it and
   answers with nothing: a function that needs more of a page than this belongs in a page test. */
const nothing = () => new Proxy(function () {}, {get: (_o, k) => k === Symbol.toPrimitive ? () => '' : k === 'length' || k === 'clientWidth' || k === 'clientHeight' ? 0 : k === 'contains' || k === 'hasAttribute' || k === 'matches' ? () => false : k === 'getAttribute' || k === 'closest' || k === 'querySelector' ? () => null : k === 'getPropertyValue' ? () => '' : nothing(), set: () => true, apply: () => undefined, construct: () => nothing()});
const bare = () => ({addEventListener() {}, removeEventListener() {}, querySelector: () => null, querySelectorAll: () => [], getElementById: () => null, createElement: nothing, createTextNode: nothing,
  documentElement: nothing(), body: null, head: nothing(), cookie: '', readyState: 'loading', activeElement: null, hidden: false});
export function script(file, has = {}) {
  const text = put(broken.faults, file, Deno.readTextFileSync(`${ROOT}/${file}`));
  const kept = new Map();
  const w = {document: bare(), location: {pathname: '/', search: '', hash: '', href: 'http://127.0.0.1/', origin: 'http://127.0.0.1'}, navigator: {userAgent: '', language: 'en'},
    localStorage: {getItem: k => kept.has(k) ? kept.get(k) : null, setItem: (k, v) => { kept.set(k, String(v)); }, removeItem: k => { kept.delete(k); }},
    Date: SmartDate, setTimeout: (f, ms) => later(f, ms), setInterval: (f, ms) => later(f, ms, true), clearTimeout: id => { clock.due = clock.due.filter(d => d.id !== id); }, clearInterval: id => { clock.due = clock.due.filter(d => d.id !== id); },
    fetch: () => { throw Error('a function test has no server: give script() a fetch'); }, addEventListener() {}, removeEventListener() {}, dispatchEvent() {}, matchMedia: () => ({matches: false, addEventListener() {}, addListener() {}}), innerWidth: 1280, innerHeight: 800, screen: {width: 1280, height: 800}, getComputedStyle: () => ({getPropertyValue: () => ''}), requestAnimationFrame: f => later(f, 16), ...has};
  w.window = w.self = w.globalThis = w;
  const names = Object.keys(w).filter(k => /^[A-Za-z_$][\w$]*$/.test(k));
  new Function(...names, text + `\n//# sourceURL=${file}`).apply(w, names.map(k => w[k]));
  return w;
}
export async function playFn(test) {
  const out = [];
  Object.assign(clock, {now: START, due: [], n: 0});
  try { await test.fn({out, ...checker(out), move: ms => clock.move(ms)}); if (!out.length) out.push({name: 'the test checked something', ok: false, seen: 'it did not'}); }
  catch (e) { out.push({name: 'the test ran to its end', ok: false, seen: String(e.stack || e).split('\n').slice(0, 6).join('\n')}); }
  return out;
}
