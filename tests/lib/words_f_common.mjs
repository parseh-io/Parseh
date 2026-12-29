// SPDX-License-Identifier: GPL-3.0-or-later
// WHAT THE a0.8.1 LANE F SUITES SHARE (tests/words_compound.mjs, tests/words_filter.mjs, tests/words_match.mjs): the
// hub over tests/words_f_harness.py's tree, a browser of either engine, the counts, the schedule written by hand.
//
//   BROWSER=webkit  Playwright's WebKit (Safari's engine) from PLAYWRIGHT_BROWSERS_PATH, a phone and a tablet with
//                   Safari's agent; otherwise Chromium from CHROME_BIN (a computer, a phone, a tablet)
//   WORDS_SHOTS=<dir> saves the screenshots
import { chromium, webkit } from 'npm:playwright-core@1.52.0';

export const root = await Deno.realPath(new URL('../..', import.meta.url));
Deno.chdir(root);
export const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
export const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
export const ENGINE = Deno.env.get('BROWSER') === 'webkit' ? 'webkit' : 'chromium';
const td = new TextDecoder();
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export const counter = {passed: 0};
export const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); counter.passed++; console.log('  ok', m); };
export const eq = (a, b, m) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error(`FAIL: ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
  counter.passed++;
  console.log('  ok', m);
};
export async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
function drain(stream, sink) {
  (async () => { const r = stream.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; sink.push(value); } })();
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
export const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
export const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1';
export const IPAD = 'Mozilla/5.0 (iPad; CPU OS 18_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.4 Mobile/15E148 Safari/604.1';

export async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}

/* The hub over a tree built by the harness (words_f_harness.py, or the one named); `env.close()` stops it and removes
   the tree. */
export async function hubUp(prefix, harness = 'tests/words_f_harness.py') {
  const TMP = await Deno.makeTempDir({prefix});
  const configBefore = (await run(PY, ['-c', OWN])).out;
  const built = await run(PY, [harness, 'build', TMP]);
  if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
  const log = [];
  // the hub's own process binds its port first and keeps it until it listens (tests/lib/bindfree.py, THE PORT HELD)
  const portfile = TMP + '.port';
  const hub = new Deno.Command(PY, {args: ['tests/lib/bindfree.py', portfile, harness, 'serve', TMP, '{port}'], cwd: root,
                                    env: {PARSEH_BIND_HOLD: '1'}, stdout: 'piped', stderr: 'piped'}).spawn();
  let ended = false;
  hub.status.then(() => { ended = true; });
  drain(hub.stdout, log); drain(hub.stderr, log);
  let B = '';
  for (const t = Date.now();;) {
    if (ended) throw Error('the hub stopped while starting:\n' + log.join(''));
    if (!B) { const p = await Deno.readTextFile(portfile).catch(() => ''); if (p) B = `http://127.0.0.1:${p}`; }
    if (B) try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
    await sleep(250);
  }
  const errors = [];
  const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
  const env = {TMP, B, log, errors,
    watch(page, label) {
      page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
      page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
      page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
    },
    async api(path, body) {
      const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
      return {status: r.status, json: await r.json().catch(() => null)};
    },
    async configSame() { return (await run(PY, ['-c', OWN])).out === configBefore; },
    async close() {
      try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
      try { await Deno.remove(TMP, {recursive: true}); } catch (_) {}
      try { await Deno.remove(portfile); } catch (_) {}
    }};
  return env;
}

/* A browser of the engine asked, and its contexts: 'desk' (1280x800, a mouse), 'narrow' (700x900), 'phone'
   (390x844, a finger), 'tablet' (820x1180, a finger); `dark` a dark colour scheme. */
export async function browserUp() {
  if (ENGINE === 'webkit') return await webkit.launch({headless: true});
  return await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
}
export async function ctxOf(browser, B, kind, dark = false) {
  const touch = kind === 'phone' || kind === 'tablet';
  const vp = {desk: [1280, 800], narrow: [700, 900], phone: [390, 844], tablet: [820, 1180]}[kind];
  const o = {viewport: {width: vp[0], height: vp[1]}, colorScheme: dark ? 'dark' : 'light'};
  if (touch) Object.assign(o, {deviceScaleFactor: 2, hasTouch: true,
    userAgent: ENGINE === 'webkit' ? (kind === 'phone' ? IPHONE : IPAD) : ANDROID}, ENGINE === 'webkit' ? {} : {isMobile: true});
  const ctx = await browser.newContext(o);
  const mode = touch ? 'mobile' : 'browser';
  await ctx.addCookies([{name: 'parseh_mode', value: mode, url: B}]);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, mode);
  // WebKit knows no clipboard permission (it refuses the context's first page for it): Chromium only
  if (ENGINE === 'chromium') await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], {origin: B});
  return ctx;
}
export async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${ENGINE}-${name}.png`, fullPage: true});
}
export const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
export const verdict = (page, re) => until(() => page.locator('#study-result').textContent().then(t => re.test(t)).catch(() => false),
                                           8000, 'the verdict ' + re);

const old = '2026-01-10T09:00:00+00:00';
export const SCHED = {
  mature: (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))}),
  learning: (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'learning', due: '2026-01-11T09:00:00+00:00', step: 1, interval: 0, ease: 2.5, reps: 1, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'new', form: 1, ref: '', trans: ''}))}),
};
// the schedule file's name, as wordstore.file_of makes it
export function fileOf(key) {
  return [...new TextEncoder().encode(key)].map(b => /[A-Za-z0-9]/.test(String.fromCharCode(b)) && b < 128
    ? String.fromCharCode(b) : '%' + b.toString(16).toUpperCase().padStart(2, '0')).join('') + '.json';
}
