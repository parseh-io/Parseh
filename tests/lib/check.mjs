// SPDX-License-Identifier: GPL-3.0-or-later
/* THE BROWSER SUITES' ONE TOOLBOX (a0.8.7 tests rework, B1; TODOs/PROMPT-a0.8.7-tests-rework.md).  Internal: under
   tests/, which no release carries.  Its own tests: tests/lib/check_test.mjs.

   Why it exists: the audit of 2026-12-23 found `until` written 106 times in 51 versions, waits that pass at once
   (waitForFunction given an async function: its Promise is truthy), timeouts thrown away, checks that cannot fail
   and taps that land on whatever covers their target.  Each of those is impossible through this module:

   WAITING
     await until(fn, what, {ms, every, show})   fn's first truthy answer (fn may be async).  ALWAYS throws on timeout:
                                                "FAIL: waited <ms> ms for <what>; last saw: <its last answer>", the
                                                last error it threw, and show()'s words if given.  `what` is required.
     await onPage(page, pred, arg, what, opts)  the same with a predicate run IN the page.  An async predicate is
                                                refused (that is the wait that passes at once).
     await changed(read, what, {to, ms})        read() once NOW, then wait until it differs from that (and, with `to`,
                                                until to(value) holds): it cannot be true at once.  Read the baseline
                                                BEFORE the gesture:
     const w = await watch(read, what); <gesture>; await w.changed({to})
     await still(read, what, {quiet, ms})       the value once it has stood still for `quiet` ms (a thing drawn twice)

   CHECKING (each prints "  ok <m>"; a failure throws "FAIL: <m>" with what was seen)
     const t = checks(name)   t.eq(got, want, m)  t.has(text, part|re, m)  t.lacks(text, part|re, m)
                              t.assert(v, m, seen)  t.check(v, m, seen) (soft: red at done(), and go on)  t.near(got, want, tol, m)  t.failed(m) (red, and go on)
                              t.skip(reason) -> "SKIP: <reason>", exit 77   t.done() -> exit 0 green / 1 red
     A suite that checked nothing is red, never green.  The same functions are exported bound to one default set
     (eq, has, lacks, assert, check, near, failed, skip, done; and sleep) for a suite that has one.

   GESTURES (a person's: the real pointer, at the target's middle, once it stands still)
     await tap(page, target, what)     a finger (the context needs hasTouch)
     await click(page, target, what)   a mouse
   target: a selector or a Locator.  Before pressing: the target is on the page, scrolled into view, standing still,
   and the element at its middle IS the target or inside it -- else it throws naming what covers it.

   HELPERS (a python -c one-shot, a harness's build, a tool: a program the suite runs to its end)
     const {out, err} = await helper(what, cmd, args, {cwd, env, makes})
                       run to its end; a code other than 0, or a path of `makes` it did not make (a file empty or
                       absent, a folder absent), throws "FAIL: <what>: ..." with the end of its stderr AT ONCE -- never
                       a suite going on with no file and failing far away at a tap

   MEASURING:  await number(name, value, unit, {bound})   written into the run's record (PARSEH_NUMBERS)

   EXIT CODES: EXIT = {green: 0, red: 1, skipped: 77} (shared with the Python runner, tests/run.py). */

export const EXIT = Object.freeze({green: 0, red: 1, skipped: 77});

/** A fixed pause.  The lint (tests/lib/browserlint.py) wants a reason beside any of 500 ms or more. */
export const sleep = ms => new Promise(r => setTimeout(r, ms));

/** A value as a failure prints it: JSON, cut at 600 characters, never throwing. */
export function fmt(v) {
  if (v === undefined) return 'undefined';
  if (typeof v === 'function') return 'a function';
  if (v instanceof RegExp) return String(v);
  if (v instanceof Error) return String(v);
  let s;
  try { s = JSON.stringify(v); } catch (_) { s = String(v); }
  if (s === undefined) s = String(v);
  return s.length > 600 ? s.slice(0, 600) + '…' : s;
}

const isThenable = v => v !== null && (typeof v === 'object' || typeof v === 'function') && typeof v.then === 'function';
const same = (a, b) => fmt(a) === fmt(b);
function needWhat(what, who) {
  if (typeof what !== 'string' || !what.trim()) throw new Error(`${who}: a wait says what it waits for (the second argument)`);
}

// ---------------------------------------------------------------- waiting

export async function until(fn, what, {ms = 20000, every = 100, show = null} = {}) {
  needWhat(what, 'until');
  const end = Date.now() + ms;
  let last, lastErr = null;
  for (;;) {
    try {
      last = await fn();
      lastErr = null;
      if (last) return last;
    } catch (e) { lastErr = e; }
    if (Date.now() >= end) break;
    await sleep(every);
  }
  let said = '';
  if (show) { try { said = '; ' + await show(); } catch (e) { said = '; (show failed: ' + e + ')'; } }
  throw new Error(`FAIL: waited ${ms} ms for ${what}; last saw: ${fmt(last)}` +
                  (lastErr ? `; last error: ${String(lastErr).split('\n')[0]}` : '') + said);
}

function refuseAsync(pred, who) {
  if (typeof pred !== 'function') throw new Error(`${who}: the predicate must be a function`);
  if (pred.constructor && pred.constructor.name === 'AsyncFunction' || /^\s*async\b/.test(String(pred)))
    throw new Error(`${who}: the predicate returns a Promise; in the page a Promise counts as true at once. ` +
                    'Read the server from this side with until(), or make the predicate plain');
}

export async function helper(what, cmd, args = [], {cwd, env, makes = []} = {}) {
  needWhat(what, 'helper');
  const o = await new Deno.Command(cmd, {args, cwd, env, stdout: 'piped', stderr: 'piped'}).output();
  const dec = new TextDecoder(), out = dec.decode(o.stdout), err = dec.decode(o.stderr);
  const tail = () => (err.trim() || out.trim() || '(it said nothing)').split('\n').slice(-8).join('\n     ');
  if (!o.success) throw new Error(`FAIL: ${what}: ${cmd} ended with code ${o.code}:\n     ${tail()}`);
  for (const p of [].concat(makes)) {
    const there = await Deno.stat(p).then(st => st.isFile ? st.size > 0 : true, () => false);
    if (!there) throw new Error(`FAIL: ${what}: it ended with code 0 and did not make ${p}:\n     ${tail()}`);
  }
  return {out, err, code: o.code};
}

export async function onPage(page, pred, arg, what, opts = {}) {
  refuseAsync(pred, 'onPage');
  needWhat(what, 'onPage');
  return until(() => page.evaluate(pred, arg), what, opts);
}

export async function changed(read, what, opts = {}) {
  needWhat(what, 'changed');
  const before = await read();
  return waitChange(read, before, what, opts);
}

async function waitChange(read, before, what, {to = null, ms = 20000, every = 100} = {}) {
  const end = Date.now() + ms;
  let last = before, lastErr = null;
  for (;;) {
    try {
      last = await read();
      lastErr = null;
      if (!same(last, before) && (!to || to(last))) return last;
    } catch (e) { lastErr = e; }
    if (Date.now() >= end) break;
    await sleep(every);
  }
  const where = same(last, before) ? `still ${fmt(before)}` : `it went from ${fmt(before)} to ${fmt(last)}, not what was wanted`;
  throw new Error(`FAIL: waited ${ms} ms for ${what} to change; ${where}` +
                  (lastErr ? `; last error: ${String(lastErr).split('\n')[0]}` : ''));
}

export async function watch(read, what) {
  needWhat(what, 'watch');
  const before = await read();
  return {before, changed: (opts = {}) => waitChange(read, before, what, opts)};
}

export async function still(read, what, {quiet = 200, ms = 20000, every = 50} = {}) {
  needWhat(what, 'still');
  const end = Date.now() + ms;
  let prev = await read(), since = Date.now();
  for (;;) {
    await sleep(every);
    const v = await read();
    if (!same(v, prev)) { prev = v; since = Date.now(); }
    else if (Date.now() - since >= quiet) return v;
    if (Date.now() >= end) throw new Error(`FAIL: ${what} never stood still for ${quiet} ms in ${ms} ms; last saw: ${fmt(v)}`);
  }
}

// ---------------------------------------------------------------- checking

// A CHECK OVER AN EMPTY LIST: `assert(rows.every(…), m)` of no rows is true and has looked at nothing (a0.8.8: a button
// shorter than a finger passed a release that way).  An `every` of nothing leaves where it was written; a check written
// around it is then marked in the log, "(over an empty list)", and counted at the end.  Of this side's lists alone: what
// runs in a page is not seen.
const place = skip => {
  const at = (new Error().stack || '').split('\n').slice(skip).map(l => /((?:file|https?):\/\/\S+?):(\d+):\d+\)?$/.exec(l)).find(m => m && !m[1].includes('/tests/lib/check.mjs'));
  return at && /\/tests\/(?:lib\/)?[^/]+\.mjs$/.test(at[1]) ? {file: at[1], line: +at[2]} : null;
};
let nothing = [];
const every = Array.prototype.every;
Object.defineProperty(Array.prototype, 'every', {configurable: true, writable: true, value: function (...a) {
  if (this.length === 0 && nothing.length < 200) { const p = place(2); if (p) nothing.push(p); }
  return every.apply(this, a);
}});
/** Whether the check being made now is written around an `every` that had nothing to look at. */
function overNothing() {
  if (!nothing.length) return false;
  const were = nothing, here = place(2);
  nothing = [];
  return !!here && were.some(p => p.file === here.file && p.line >= here.line && p.line <= here.line + 8);
}

export function checks(name = '', {quiet = false} = {}) {
  const t = {name, passed: 0, failures: [], skips: [], empty: 0};
  const ok = (m, empty = false) => { t.passed++; if (empty) t.empty++; if (!quiet) console.log('  ok', m + (empty ? '  (over an empty list)' : '')); };
  const fail = text => { throw new Error('FAIL: ' + text); };
  const msg = (m, who) => { if (typeof m !== 'string' || !m.trim()) throw new Error(`${who}: a check says what it checks (its message)`); return m; };
  t.eq = (got, want, m) => {
    msg(m, 'eq');
    if (!same(got, want)) fail(`${m}\n     got  ${fmt(got)}\n     want ${fmt(want)}`);
    ok(m);
  };
  const look = (text, part) => part instanceof RegExp ? part.test(String(text)) : String(text).includes(part);
  t.has = (text, part, m) => {
    msg(m, 'has');
    if (!look(text, part)) fail(`${m}: wanted ${fmt(part)} in ${fmt(String(text))}`);
    ok(m);
  };
  t.lacks = (text, part, m) => {
    msg(m, 'lacks');
    if (look(text, part)) fail(`${m}: did not want ${fmt(part)} in ${fmt(String(text))}`);
    ok(m);
  };
  t.assert = (v, m, seen) => {
    msg(m, 'assert');
    if (isThenable(v)) throw new Error(`assert: ${m}: was given a Promise (await it first)`);
    if (!v) fail(m + (seen === undefined ? '' : `\n     saw  ${fmt(seen)}`));
    ok(m, overNothing());
  };
  t.near = (got, want, tol, m) => {
    msg(m, 'near');
    if (!(typeof got === 'number' && Math.abs(got - want) <= tol)) fail(`${m}\n     got  ${fmt(got)}\n     want ${want} ± ${tol}`);
    ok(m);
  };
  // a SOFT check: like assert, but a failure is recorded (red at done()) and the suite goes on to its next check --
  // the old suites' check(cond, m), kept in that one form so their reports still list every failure of a run
  t.check = (v, m, seen) => {
    msg(m, 'check');
    if (isThenable(v)) throw new Error(`check: ${m}: was given a Promise (await it first)`);
    if (v) ok(m, overNothing()); else t.failed(m + (seen === undefined ? '' : `  (saw ${fmt(seen)})`));
  };
  t.failed = m => { m = String(m).replace(/^FAIL: /, ''); t.failures.push(m); console.log('  FAIL', m); };
  // a check that could not be made here (a part not installed, a form not available): said, with its reason, and
  // the suite goes on; any skip ends the suite 77 (skipped in part, or whole when nothing else ran), never 0
  t.skipped = (what, reason) => {
    msg(what, 'skipped');
    if (typeof reason !== 'string' || !reason.trim()) throw new Error(`skipped: ${what}: a skip says why (its reason)`);
    t.skips.push({test: what, reason});
    if (!quiet) console.log('  skipped', what + ':', reason);
  };
  t.counts = () => ({passed: t.passed, failed: t.failures.length, skipped: t.skips.length});
  t.code = () => t.failures.length ? EXIT.red : t.skips.length ? EXIT.skipped : t.passed === 0 ? EXIT.red : EXIT.green;
  const tell = () => console.log('COUNTS ' + JSON.stringify(t.counts()));
  t.skip = reason => { console.log('SKIP: ' + reason); t.skips.push({test: null, reason}); tell(); Deno.exit(EXIT.skipped); };
  t.done = () => {
    const c = t.code();
    console.log(`\n${t.name ? t.name + ': ' : ''}${t.passed} checks passed` +
                (t.skips.length ? `, ${t.skips.length} SKIPPED (not green)` : '') +
                (t.failures.length ? `, ${t.failures.length} FAILED:\n  ` + t.failures.join('\n  ') : '') +
                (t.passed === 0 && !t.failures.length && !t.skips.length ? ' -- nothing was checked, which is red' : ''));
    if (t.empty) console.log(`${t.empty} of them over an empty list`);
    for (const k of t.skips) console.log('SKIP: ' + (k.test ? k.test + ': ' : '') + k.reason);
    tell();
    Deno.exit(c);
  };
  return t;
}

const main = checks('');
export const eq = (...a) => main.eq(...a);
export const has = (...a) => main.has(...a);
export const lacks = (...a) => main.lacks(...a);
export const assert = (...a) => main.assert(...a);
export const near = (...a) => main.near(...a);
export const check = (...a) => main.check(...a);
export const failed = m => main.failed(m);
export const skip = reason => main.skip(reason);
export const skipped = (what, reason) => main.skipped(what, reason);
export const done = () => main.done();
export const counts = () => main.counts();

// ---------------------------------------------------------------- measurements

/** A measured number, for the run's record: printed, and appended as one JSON line to the file PARSEH_NUMBERS names
    (the runner, tests/run_browser.py, sets it and puts the lines in its record).  A timing check stays a check
    (judged against its bound); this is what it measured, so a slowdown shows before it crosses the bound. */
export async function number(name, value, unit, {bound} = {}) {
  if (typeof value !== 'number' || !Number.isFinite(value)) throw new Error(`number: ${name}: wants a number, got ${fmt(value)}`);
  const line = {name, value, unit};
  if (bound !== undefined) line.bound = bound;
  console.log(`  number ${name}: ${value} ${unit}` + (bound !== undefined ? ` (bound ${bound})` : ''));
  const f = Deno.env.get('PARSEH_NUMBERS');
  if (f) await Deno.writeTextFile(f, JSON.stringify(line) + '\n', {append: true});
}

// ---------------------------------------------------------------- gestures

function describe(d) {
  if (!d) return 'nothing';
  return d.tag + (d.id ? '#' + d.id : '') + (d.cls ? '.' + d.cls.split(/\s+/).filter(Boolean).join('.') : '') +
         (d.text ? ` ${fmt(d.text)}` : '');
}

// run in the page: el's scrolling ancestors moved by scrollTop until it stands in the window's middle (where it
// already stands inside the window, nothing moves)
export function scrollTopIntoView(el) {
  const inside = () => { const b = el.getBoundingClientRect(); return b.top >= 0 && b.bottom <= innerHeight; };
  for (let p = el.parentElement; p && !inside(); p = p.parentElement) {
    const st = getComputedStyle(p);
    if (!/(auto|scroll)/.test(st.overflowY) || p.scrollHeight <= p.clientHeight) continue;
    const b = el.getBoundingClientRect(), pb = p.getBoundingClientRect();
    p.scrollTop += (b.top + b.height / 2) - (pb.top + pb.height / 2);
  }
  if (!inside()) document.scrollingElement.scrollTop += el.getBoundingClientRect().top - innerHeight / 2;
}

async function aim(page, target, what, {ms = 10000} = {}) {
  needWhat(what, 'a gesture');
  const loc = typeof target === 'string' ? page.locator(target).first() : target;
  const name = typeof target === 'string' ? target : 'the target';
  const end = Date.now() + ms;
  while (!(await loc.count().catch(() => 0))) {
    if (Date.now() >= end) throw new Error(`FAIL: ${what}: ${name} is not on the page (waited ${ms} ms)`);
    await sleep(50);
  }
  await loc.scrollIntoViewIfNeeded({timeout: Math.max(1000, end - Date.now())}).catch(e => {
    throw new Error(`FAIL: ${what}: ${name} could not be scrolled into view: ${String(e).split('\n')[0]}`);
  });
  // in the emulated app form scrollIntoView moves nothing (pages, 12-26): a target still outside the window is
  // brought to its middle by each scrolling ancestor's scrollTop, nearest first
  await loc.evaluate(scrollTopIntoView).catch(() => {});
  const box = await still(() => loc.boundingBox(), `${what}: ${name} to stand still`, {quiet: 120, ms: Math.max(500, end - Date.now()), every: 40});
  if (!box || box.width < 1 || box.height < 1) throw new Error(`FAIL: ${what}: ${name} has no size on the screen (${fmt(box)})`);
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  const hit = await loc.evaluate((el, [px, py]) => {
    const h = document.elementFromPoint(px, py);
    if (h && (h === el || el.contains(h))) return {ok: true};
    const d = h && {tag: h.tagName.toLowerCase(), id: h.id, cls: typeof h.className === 'string' ? h.className : '',
                    text: (h.textContent || '').trim().slice(0, 40)};
    return {ok: false, by: d};
  }, [x, y]);
  if (!hit.ok) throw new Error(`FAIL: ${what}: the point (${Math.round(x)}, ${Math.round(y)}) is covered by ${describe(hit.by)}, not ${name}`);
  return {x, y};
}

export async function tap(page, target, what, opts = {}) {
  const {x, y} = await aim(page, target, what, opts);
  await page.touchscreen.tap(x, y);
}

export async function click(page, target, what, opts = {}) {
  const {x, y} = await aim(page, target, what, opts);
  await page.mouse.click(x, y);
}
