// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE ALONE (kind B): one browser for the whole run, a new context a test, Parseh's own handler answering
   behind it with no server (scene.py), and a clock the test moves (a0.8.8).  Internal: under tests/, which no release carries.  How a test is written, with
   what t has: tests/smart/README.md.

   WHY IT CANNOT BE LATE.  Nothing here waits for a time.
     * Date, setTimeout, setInterval, requestAnimationFrame and performance.now of the page stand still (Playwright's
       clock) until t.move(ms) or t.settle() moves them, and then everything due in between has run, in its order.
     * A request is answered by a fork of run.py's process, down a pipe; t.settle() ends when every one the page made has been answered and
       nothing in it has asked, changed or moved during 300 ms of the PAGE's time.
     * A CSS transition or animation that ends is put at its end, at once; a scroll that glides arrives.
   What is waited for is a message from the browser that it has done what it was told, which comes at any speed.  If one
   never comes the test is red after HANG (30 s) and says what was missing: that is a stop, not a wait. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { Buffer } from 'node:buffer';

export const ROOT = new URL('../..', import.meta.url).pathname.replace(/\/$/, '');
export const BASE = 'http://127.0.0.1:8000';                  // an address nobody listens on: every request ends here
const KEY = 'smart-test-key-0123456789abcdefghijklmnopqrs', START = '2026-01-15T09:00:00Z', STOP = 30000;
const real = {timeout: globalThis.setTimeout, clear: globalThis.clearTimeout};
const UA = (m, d) => `Mozilla/5.0 (Linux; Android 14; ${d}; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/151.0.7922.34${m ? ' Mobile' : ''} Safari/537.36`;
const PHONE = UA(true, 'Pixel 8 Build/AP2A.240805.005'), TABLET = UA(false, 'SM-X710 Build/UP1A.231005.007');
/* THE FORMS: the launcher's seven (tests/lib/applaunch.mjs, the same sizes), a computer, a phone's browser.  kb: the share
   of the height the on-screen keyboard takes; kit: what the device kit measures (html[data-form]). */
export const FORMS = {
  'phone':           {w: 390,  h: 844,  dsf: 2.625, kb: 0.42, ua: PHONE,  kit: 'narrow'},
  'phone-sideways':  {w: 844,  h: 390,  dsf: 2.625, kb: 0.60, ua: PHONE,  kit: 'short'},
  'tablet':          {w: 800,  h: 1280, dsf: 2,     kb: 0.33, ua: TABLET, kit: 'medium'},
  'tablet-sideways': {w: 1280, h: 800,  dsf: 2,     kb: 0.45, ua: TABLET, kit: 'wide'},
  'split':           {w: 600,  h: 900,  dsf: 2,     kb: 0.38, ua: TABLET, kit: 'medium'},
  'tablet-768':      {w: 768,  h: 1024, dsf: 2,     kb: 0.33, ua: TABLET, kit: 'medium'},
  'tablet-1133':     {w: 1133, h: 744,  dsf: 2,     kb: 0.45, ua: TABLET, kit: 'wide'},
};
export const APP_FORMS = Object.keys(FORMS);
Object.assign(FORMS, {
  'tablet-mouse': {w: 1280, h: 800, dsf: 1, mouse: true, ua: undefined, kit: 'wide'},
  'desk':  {w: 1280, h: 800, dsf: 1, mouse: true, ua: undefined},
  'mobile': {w: 390, h: 844, dsf: 2, kb: 0.42, ua: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36'},
});

export const TESTS = [];
export function page(name, opts, fn) { TESTS.push({name, opts, fn, file: current.file}); }
export const current = {file: ''};                            // the file being read, set by run.mjs

/* ---------------- checks: each has a name, and one that fails lets the next ones speak */
export const show = v => { let s; try { s = v instanceof RegExp ? String(v) : JSON.stringify(v); } catch (_) { s = String(v); } s = s === undefined ? String(v) : s; return s.length > 700 ? s.slice(0, 700) + '…' : s; };
export function checker(out) {
  const say = (ok, name, seen) => { if (!name) throw Error('a check says what it checks'); out.push({name, ok: !!ok, seen: ok ? undefined : seen}); return !!ok; };
  return {
    ok: (v, name, seen) => say(v, name, seen === undefined ? show(v) : show(seen)),
    eq: (got, want, name) => say(JSON.stringify(got) === JSON.stringify(want), name, `got ${show(got)}, want ${show(want)}`),
    has: (text, part, name) => say(part instanceof RegExp ? part.test(text) : String(text).includes(part), name, `${show(part)} is not in ${show(text)}`),
    lacks: (text, part, name) => say(String(text).length > 0 && !(part instanceof RegExp ? part.test(text) : String(text).includes(part)), name, `${show(part)} is in ${show(text)}`),
    near: (got, want, tol, name) => say(Math.abs(got - want) <= tol, name, `got ${got}, want ${want} within ${tol}`),
    // every one of a list, which must not be empty
    all: (list, pred, name) => say(list.length > 0 && list.every(pred), name, list.length ? show(list.filter(x => !pred(x))) : 'the list is empty'),
  };
}

/* ---------------- the handler behind the page: a fork of run.py's process, at the other end of a pipe (scene.py) */
class Line {
  constructor(conn) { this.conn = conn; this.kept = new Uint8Array(0); this.turn = Promise.resolve(); }
  static async open(path) { return new Line(await Deno.connect({transport: 'unix', path})); }
  async more() { const b = new Uint8Array(65536), n = await this.conn.read(b); if (n === null) throw Error('the process behind the page is gone'); const k = new Uint8Array(this.kept.length + n); k.set(this.kept); k.set(b.subarray(0, n), this.kept.length); this.kept = k; }
  /* one thing at a time, in the order it was said */
  say(head, body) {
    const go = async () => {
      const b = body || new Uint8Array(0), h = new TextEncoder().encode(JSON.stringify({...head, n: b.length}) + '\n'), all = new Uint8Array(h.length + b.length);
      all.set(h); all.set(b, h.length);
      for (let i = 0; i < all.length;) i += await this.conn.write(all.subarray(i));
      let i; while ((i = this.kept.indexOf(10)) < 0) await this.more();
      const r = JSON.parse(new TextDecoder().decode(this.kept.subarray(0, i)));
      this.kept = this.kept.slice(i + 1);
      while (this.kept.length < r.n) await this.more();
      r.body = this.kept.slice(0, r.n); this.kept = this.kept.slice(r.n);
      return r;
    };
    return this.turn = this.turn.then(go, go);
  }
  close() { try { this.conn.close(); } catch (_) { /* closed already */ } }
}
/* the scripts, styles and pictures every page shares: the handler's own answer, asked once a run -- and once for the app
   mode, where Parseh writes some of them otherwise */
const SHARED = /^\/(lib|studio\/static|youtube\/lib)\//, shared = new Map();
const HERE = {'/lib/': 'lib/', '/studio/static/': 'markdown/app/static/', '/youtube/lib/': 'youtube/lib/'};
export const TYPES = {png: 'image/png', jpg: 'image/jpeg', svg: 'image/svg+xml', mp3: 'audio/mpeg', webm: 'audio/webm'};
export function put(faults, file, text) {                      // prove.py's faults ({file, from, to}), put in as the file is read
  for (const f of faults.filter(f => f.file === file)) { if (text.split(f.from).length !== 2) throw Error(`the fault's text is not once in ${file}: ${f.from}`); text = text.replace(f.from, () => f.to); }
  return text;
}
function broken(faults, path, r) {
  const at = faults.length && Object.keys(HERE).find(u => path.startsWith(u)), file = at && HERE[at] + path.slice(at.length).split('?')[0];
  return at && faults.some(f => f.file === file) ? {...r, body: new TextEncoder().encode(put(faults, file, new TextDecoder().decode(r.body)))} : r;
}

/* ---------------- before the page's own scripts */
function inPage() {
  const raf = window.requestAnimationFrame.bind(window), post = new MessageChannel(), turns = [];
  post.port1.onmessage = () => turns.shift()();
  const turn = () => new Promise(go => { turns.push(go); post.port2.postMessage(0); });
  const S = {out: 0, asked: 0, errors: []};
  Object.defineProperty(window, '__stage', {value: S});
  const was = window.fetch;
  window.fetch = function () { S.out++; S.asked++; const p = was.apply(this, arguments); const end = () => { S.out--; }; p.then(end, end); return p; };
  const send = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function () { S.out++; S.asked++; this.addEventListener('loadend', () => { S.out--; }); return send.apply(this, arguments); };
  // a glide arrives: what is tested is where it goes
  for (const [o, names] of [[Element.prototype, ['scrollIntoView', 'scrollTo', 'scrollBy', 'scroll']], [window, ['scrollTo', 'scrollBy', 'scroll']]])
    for (const n of names) { const f = o[n]; o[n] = function (a) { return a && typeof a === 'object' ? f.call(this, Object.assign({}, a, {behavior: 'instant'})) : f.apply(this, arguments); }; }
  // what the browser does on its own and says when it has done: waited for by that word, never by a time
  const kept = p => { S.out++; const end = () => { S.out--; }; Promise.resolve(p).then(end, end); return p; };
  const does = (o, ...names) => { if (o) for (const n of names) { const f = o[n]; if (typeof f === 'function') o[n] = function () { return kept(f.apply(this, arguments)); }; } };
  does(navigator.mediaDevices && Object.getPrototypeOf(navigator.mediaDevices), 'getUserMedia');
  does(window.Blob && Blob.prototype, 'arrayBuffer', 'text');
  does(window.SubtleCrypto && SubtleCrypto.prototype, 'digest', 'importKey', 'sign', 'encrypt', 'decrypt');
  does(window.CacheStorage && CacheStorage.prototype, 'open', 'match', 'keys', 'delete', 'has');
  does(window.Cache && Cache.prototype, 'match', 'put', 'add', 'addAll', 'keys', 'delete');
  does(window, 'createImageBitmap');
  const heard = (e, ...words) => kept(new Promise(go => { for (const w of words) e.addEventListener(w, go, {once: true}); }));
  const says = (o, n, ...words) => { if (!o) return; const f = o[n]; o[n] = function () { const e = f.apply(this, arguments); heard(e, ...words); return e; }; };
  says(window.IDBFactory && IDBFactory.prototype, 'open', 'success', 'error', 'blocked');
  says(window.IDBFactory && IDBFactory.prototype, 'deleteDatabase', 'success', 'error', 'blocked');
  says(window.IDBDatabase && IDBDatabase.prototype, 'transaction', 'complete', 'abort', 'error');
  if (window.MediaRecorder) { const stop = MediaRecorder.prototype.stop; MediaRecorder.prototype.stop = function () { if (this.state !== 'inactive') heard(this, 'stop', 'error'); return stop.apply(this, arguments); }; }
  for (const n of ['readAsArrayBuffer', 'readAsDataURL', 'readAsText']) { const f = FileReader.prototype[n]; FileReader.prototype[n] = function () { heard(this, 'loadend'); return f.apply(this, arguments); }; }
  // a frame really drawn: the scroll events before it, the styles, the layout and the observers in it, what they set going after it
  S.drawn = async () => { await turn(); await new Promise(go => raf(go)); await turn(); };
  S.look = async () => {
    await S.drawn();
    let ended = 0;
    for (const a of document.getAnimations()) {
      if (a.playState === 'idle' || a.playState === 'finished' || !a.effect) continue;
      if (Number.isFinite(a.effect.getComputedTiming().endTime)) { try { a.finish(); ended++; } catch (_) { /* taken away meanwhile */ } }
    }
    if (ended) await S.drawn();
    const imgs = [...document.images].filter(i => !i.complete && i.loading !== 'lazy').length + [...document.querySelectorAll('audio,video')].filter(m => m.networkState === 2 && m.readyState < 1).length;
    const b = document.body, boxes = b ? [...document.querySelectorAll('[class*=sheet],[class*=bar],[role=dialog],textarea,[data-pane]')].map(e => { const r = e.getBoundingClientRect(); return r.x + r.y * 3 + r.height * 7 + e.scrollTop; }).join() : '';
    return {busy: S.out > 0 || imgs > 0 || document.readyState !== 'complete' || document.fonts.status !== 'loaded', ended,
      shape: [S.asked, location.href, b ? b.innerHTML.length : 0, document.documentElement.scrollHeight, scrollX, scrollY, innerWidth, innerHeight, document.documentElement.outerHTML.slice(0, 600).length, boxes].join('|')};
  };
}

let browser = null;
export async function openBrowser() {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true,
    args: ['--use-fake-device-for-media-stream', '--disable-frame-rate-limit', '--disable-gpu-vsync', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1']});
  return browser;
}
export const closeBrowser = () => browser && browser.close();

const hang = (p, what, ms) => { let t; return Promise.race([p, new Promise((_, no) => { t = real.timeout(() => no(Error(`never: ${what()}`)), ms); })]).finally(() => real.clear(t)); };

/* ---------------- one test */
/* `faults` and `cover`: prove.py's.  cover -> out.cover = {file: [[from, to], ...]}, what of each script and style was used */
export async function play(test, ...more) {
  const out = await played(test, ...more);
  // the stage's own tests (page/tools.mjs): the checks that must be red there
  for (const name of test.opts.reddens || []) { const c = out.find(c => c.name === name); if (c) Object.assign(c, {ok: !c.ok, seen: c.ok ? 'it was green' : null}); else out.push({name, ok: false, seen: 'said nothing'}); }
  return out;
}
async function played(test, where, faults = [], cover = false) {
  const out = [], HANG = faults.length ? 6000 : STOP, o = test.opts, f = FORMS[o.form || 'desk'];
  if (!f) throw Error(`no such form: ${o.form}`);
  const line = await Line.open(where), sc = await line.say({do: 'start', scene: o.scene, faults: faults.filter(f => f.file.endsWith('.py')), cover});
  if (sc.failed) { line.close(); out.push({name: 'the scene was set', ok: false, seen: sc.failed}); return out; }
  const app = sc.app, mobile = app || o.form === 'mobile' || !!o.mobile;
  const ctx = await browser.newContext({viewport: {width: f.w, height: f.h}, deviceScaleFactor: f.dsf, isMobile: !f.mouse, hasTouch: !f.mouse,
    ...(f.ua ? {userAgent: f.ua} : {}), locale: 'en-GB', timezoneId: 'UTC', serviceWorkers: 'block',
    screen: {width: Math.min(f.w, f.h), height: Math.max(f.w, f.h)}, colorScheme: o.dark ? 'dark' : 'light'});
  const errors = [], away = [], holding = [], waiting = [];
  let over = false;                                           // the test has said all it had to
  let passed = 0;                                             // ms of the page's clock gone by: the handler's stands with it
  const t = {out, form: o.form || 'desk', kit: f.kit, size: f, notes: sc.notes, asked: [], ...checker(out)};
  t.wrote = re => t.asked.filter(a => a.method !== 'GET' && a.method !== 'HEAD' && (!re || re.test(a.path)));
  try {
    await ctx.addCookies([{name: 'parseh_mode', value: mobile ? 'mobile' : 'browser', url: BASE}, ...(app ? [{name: 'parseh_app_key', value: KEY, url: BASE}] : []),
      ...Object.entries(o.cookies || {}).map(([name, value]) => ({name, value, url: BASE}))]);
    await ctx.addInitScript(inPage);
    await ctx.addInitScript(([m, more]) => { try { if (!sessionStorage.getItem('__stage')) { sessionStorage.setItem('__stage', '1'); localStorage.setItem('parseh_mode', m); for (const [k, v] of Object.entries(more)) localStorage.setItem(k, v); } } catch (_) { /* no storage here */ } },
      [mobile ? 'mobile' : 'browser', o.storage || {}]);
    if (o.allow) await ctx.grantPermissions(o.allow, {origin: BASE});
    if (app) await bridge(ctx, t);
    const gone = e => { if (!/closed|already handled|navigat|aborted|Invalid InterceptionId/i.test(e.message)) errors.push('the stage could not answer: ' + e.message); };
    const ask = async (method, path, headers, body) => {
      const mine = `${app ? 'app' : mobile ? 'mobile' : ''} ${path}`;
      if (method === 'GET' && SHARED.test(path) && shared.has(mine)) return broken(faults, path, shared.get(mine));
      const r = await line.say({do: 'ask', method, path, headers: {...headers, host: '127.0.0.1:8000', connection: 'close', ...(body ? {'content-length': String(body.length)} : {})}, at: passed}, body);
      if (r.failed) { errors.push(`the server's own error, asked ${method} ${path}: ${r.failed}`); return {status: 500, headers: [], cookies: [], body: new Uint8Array(0)}; }
      if (method === 'GET' && SHARED.test(path) && !r.waiting) { shared.set(mine, r); return broken(faults, path, r); }
      return r;
    };
    const give = async (route, r) => {
      const headers = Object.fromEntries(r.headers.filter(([k]) => !/^(content-length|connection|cache-control|transfer-encoding|content-encoding-x)$/.test(k)));
      headers['cache-control'] = 'no-store';
      if (r.cookies.length) await ctx.addCookies(r.cookies.map(c => { const [kv] = c.split(';'), i = kv.indexOf('='); return {name: kv.slice(0, i), value: kv.slice(i + 1), url: BASE, ...(/Max-Age=0/i.test(c) ? {expires: 1} : {})}; }).filter(c => c.value !== ''));
      return route.fulfill({status: r.status, headers, body: Buffer.from(r.body)}).catch(gone);
    };
    /* the questions the server keeps open, asked again: something may have changed */
    const again = async () => { for (const w of waiting.splice(0)) { const r = await ask(...w.ask); if (r.waiting) waiting.push(w); else await give(w.route, r); } };
    const answer = async (route, req) => {
      const u = new URL(req.url()), path = u.pathname + u.search, method = req.method();
      if (u.origin !== BASE) { away.push(`${method} ${req.url()}`); return route.abort().catch(gone); }
      const body = req.postDataBuffer(), one = {method, path, body: null};
      if (body) { one.body = req.postData(); try { one.body = JSON.parse(one.body); } catch (_) { /* not JSON: kept as text */ } }
      if (!SHARED.test(path)) t.asked.push(one);
      let mine = null;
      for (const h of [...holding]) if (h.open && h.re.test(method + ' ' + path)) {
        h.seen++;
        if (h.lose === 'before') return route.abort('connectionreset').catch(gone);
        if (h.early) mine = await ask(method, path, await req.allHeaders(), body);
        if (h.lose) return route.abort('connectionreset').catch(gone);
        await h.gate;
      }
      const headers = await req.allHeaders(), r = mine || await ask(method, path, headers, body);
      if (r.waiting) { waiting.push({route, ask: [method, path, headers, body]}); return; }
      await give(route, r);
      if (method !== 'GET' && method !== 'HEAD' && waiting.length) await again();
    };
    await ctx.route('**/*', (route, req) => over ? route.abort().catch(() => {}) : answer(route, req).catch(e => { if (!over) errors.push('the stage could not answer: ' + e.message); }));
    const p = t.page = await ctx.newPage();
    p.setDefaultTimeout(HANG);
    await p.clock.install({time: START});
    await p.clock.pauseAt(new Date(Date.parse(START) + 1000));
    passed = 1000;
    t.cdp = await ctx.newCDPSession(p);
    p.on('pageerror', e => errors.push('threw: ' + e.message));
    // (the two left out: a refusal is said by `response` below; a sandboxed frame of a page refuses the stage's own script)
    p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|^Blocked script execution in 'about:blank'/.test(m.text())) errors.push('logged: ' + m.text()); });
    p.on('response', r => { if (r.status() >= 400 && !(o.refusals || []).some(x => x.test(r.url()))) errors.push(`${r.status()} ${r.request().method()} ${r.url().slice(BASE.length)}`); });

    /* TIME: move the page's clock, and the server's with it, and let what fell due be answered and drawn */
    const look = () => hang(p.evaluate(() => window.__stage ? window.__stage.look() : {busy: true, shape: ''}).catch(e => { if (/navigat|destroyed|closed/i.test(e.message)) return {busy: true, shape: 'leaving'}; throw e; }),
                            () => 'the page drew what it was told', HANG);
    async function quietNet() { const t0 = performance.now(); for (;;) { const l = await look(); if (!l.busy || holding.some(h => h.open && h.seen)) return l; if (performance.now() - t0 > HANG) throw Error('never: every request of the page answered, its fonts and pictures in'); } }
    // (what a timer of the page's throws comes back here, once the others have run: it is the page's error, not the test's)
    const tick = async ms => { passed += ms; await p.clock.runFor(ms).catch(e => { if (!/_callFirstTimer/.test(e.stack || '')) throw e; errors.push('threw: ' + e.message.replace('clock.runFor: ', '').split('\n')[0]); }); };
    // (first what is under way arrives: an answer comes at the hour it was asked at, before any later one, on any computer)
    t.move = async ms => { await quietNet(); while (ms > 0) { const step = Math.min(ms, 1000); await tick(step); ms -= step; await again(); await quietNet(); } };
    t.settle = async (quiet = 300) => {
      let was = (await quietNet()).shape;
      for (let k = 0; ; k++) {
        if (k > 60) throw Error(`the page never stood still: ${60 * quiet / 1000} s of its own time went by, and it still moved`);
        await tick(quiet);
        const l = await quietNet();
        if (l.shape === was && !l.ended) return;
        was = l.shape;
      }
    };
    t.drawn = quietNet;                                      // the requests answered and the page drawn, its clock left where it is
    t.later = async label => { const r = await line.say({do: 'later', label, at: passed}); if (r.failed) throw Error(r.failed); await again(); await t.settle(); return r.said; };
    /* the server asked by the test itself, not by the page: what is kept now, or what another page did meanwhile */
    const own = async (method, path, body) => { const b = body === undefined ? null : new TextEncoder().encode(JSON.stringify(body));
      const r = await line.say({do: 'ask', method, path, headers: {host: '127.0.0.1:8000', ...(app ? {cookie: `parseh_app_key=${KEY}`} : {}), ...(b ? {'content-type': 'application/json', 'content-length': String(b.length), origin: BASE, 'sec-fetch-site': 'same-origin'} : {})}, at: passed}, b);
      if (r.failed || r.waiting) throw Error(`the server, asked ${method} ${path}: ${r.failed || 'waits'}`);
      if (b) await again();
      return JSON.parse(new TextDecoder().decode(r.body)); };
    t.get = path => own('GET', path);
    t.post = (path, body) => own('POST', path, body);
    t.open = async path => { await p.goto(BASE + path, {waitUntil: 'commit'}); await t.settle(); };
    t.reload = async () => { await p.reload({waitUntil: 'commit'}); await t.settle(); };

    /* WHAT THE PAGE SHOWS */
    t.see = (fn, arg) => p.evaluate(fn, arg);
    t.text = sel => p.evaluate(s => { const e = document.querySelector(s); return e && e.textContent; }, sel);
    t.texts = sel => p.evaluate(s => [...document.querySelectorAll(s)].map(e => e.textContent.trim()), sel);
    t.count = sel => p.evaluate(s => document.querySelectorAll(s).length, sel);
    t.attr = (sel, a) => p.evaluate(([s, a]) => { const e = document.querySelector(s); return e && e.getAttribute(a); }, [sel, a]);
    t.shown = sel => p.evaluate(s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'), sel);
    t.box = sel => p.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {left: r.left, top: r.top, right: r.right, bottom: r.bottom, w: r.width, h: r.height, W: Math.min(innerWidth, document.documentElement.clientWidth || innerWidth), H: innerHeight}; }, sel);
    /* (what goes past the page as it is laid out: a phone's browser draws a page that is too wide smaller, and its innerWidth
       is then the too wide page's own) */
    t.sideways = () => p.evaluate(() => document.scrollingElement.scrollWidth - document.documentElement.clientWidth);
    /* what a finger cannot take: each control in sight under 48 px (a link in running text aside) */
    t.small = (scope = 'body', but = '') => p.evaluate(([scope, but]) => [...document.querySelectorAll(scope)].flatMap(root => [...root.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[tabindex]:not([tabindex="-1"])')])
      .filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !(but && e.closest(but)) &&
        !(e.tagName === 'A' && e.parentElement.closest('p,li,dd,td,.sheet') && e.parentElement.textContent.trim().length > e.textContent.trim().length + 20))
      .map(e => { const l = (e.type === 'checkbox' || e.type === 'radio') && e.closest('label'), r = (l || e).getBoundingClientRect(); return [(e.id || e.className || e.tagName) + ' «' + (e.textContent || '').trim().slice(0, 20) + '»', r.width, r.height]; })
      .filter(([, w, h]) => w < 47.5 || h < 47.5).map(([n, w, h]) => `${n} ${Math.round(w)}x${Math.round(h)}`), [scope, but]);
    t.targets = (scope = 'body') => p.evaluate(s => [...document.querySelectorAll(s)].flatMap(r => [...r.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary')]).filter(e => e.getClientRects().length).length, scope);

    /* WHAT A PERSON DOES, each settled after it (settle: false leaves the clock where it is) */
    t.bring = async sel => { const moved = await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); if (!e) return false; const y = e.getClientRects()[0].top; e.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'}); return e.getClientRects()[0].top !== y; }, sel);
      if (moved) await t.settle(); };
    // the middle of the control, if a finger put there would touch it
    t.at = async sel => { const a = await p.evaluate(s => {
      const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length);
      if (!e) return {why: 'nothing on the page is ' + s};
      const r = e.getClientRects()[0], x = (Math.max(0, r.left) + Math.min(innerWidth, r.right)) / 2, y = (Math.max(0, r.top) + Math.min(innerHeight, r.bottom)) / 2, h = document.elementFromPoint(x, y);
      if (e.disabled) return {why: s + ' is greyed'};
      return h && (h === e || e.contains(h) || h.closest('label') && h.closest('label').contains(e)) ? {x, y} : {why: `${s} is covered by ${h ? h.tagName + '#' + h.id + '.' + h.className : 'nothing: it is off the screen'}`}; }, sel);
      if (a.why) throw Error('cannot press: ' + a.why); return a; };
    const after = async settle => { if (settle) await t.settle(); };
    t.tapAt = async (x, y, {settle = true} = {}) => { await p.touchscreen.tap(x, y); await after(settle); };
    t.press = async (sel, {settle = true, scroll = true} = {}) => { if (scroll) await t.bring(sel); const {x, y} = await t.at(sel); if (f.mouse) await p.mouse.click(x, y); else await p.touchscreen.tap(x, y); await after(settle); };
    t.hold = async (sel, ms = 700) => { await t.bring(sel); const {x, y} = await t.at(sel);
      await t.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]}); await t.move(ms); await t.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); await t.settle(); };
    t.over = async sel => { await t.bring(sel); const {x, y} = await t.at(sel); await p.mouse.move(x, y); await t.settle(); };
    t.drag = async ([x, y], [X, Y]) => { await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(X, Y, {steps: 5}); await p.mouse.up(); await t.settle(); };
    t.key = async (k, {settle = true} = {}) => { await p.keyboard.press(k); await after(settle); };
    t.type = async (sel, words, {settle = true} = {}) => { if (sel) { await t.press(sel); if (!await p.evaluate(s => document.querySelector(s) === document.activeElement, sel)) throw Error('pressed, and the focus is not in ' + sel); } await p.keyboard.insertText(words); await after(settle); };
    t.fill = async (sel, words, {settle = true} = {}) => { await p.evaluate(([s, w]) => { const e = document.querySelector(s); e.focus(); const d = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), 'value'); d.set.call(e, w); e.dispatchEvent(new Event('input', {bubbles: true})); }, [sel, words]); await after(settle); };
    t.choose = async (sel, v) => { await p.evaluate(([s, v]) => { const e = document.querySelector(s); if (![...e.options].some(o => o.value === v)) throw Error(s + ' offers no ' + v); e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); }, [sel, v]); await t.settle(); };
    t.compose = async (words, {settle = true} = {}) => { await t.cdp.send('Input.imeSetComposition', {text: words, selectionStart: words.length, selectionEnd: words.length}); await after(settle); };
    t.composed = async words => { await t.cdp.send('Input.insertText', {text: words}); await t.settle(); };
    t.blur = async () => { await p.evaluate(() => document.activeElement && document.activeElement.blur()); await t.settle(); };
    // a file of the checkout, as the app's chooser hands it over (t.app.files)
    t.picture = (name, from) => ({name, type: TYPES[name.split('.').pop()] || 'application/octet-stream', data: Buffer.from(Deno.readFileSync(ROOT + '/' + from)).toString('base64')});

    /* THE DEVICE: turned, its keyboard, its size */
    const metrics = async (form, up) => { const g = FORMS[form], h = up ? Math.round(g.h * (1 - g.kb)) : g.h; await p.setViewportSize({width: g.w, height: h});
      if (!g.mouse) { await t.cdp.send('Emulation.setDeviceMetricsOverride', {width: g.w, height: h, deviceScaleFactor: g.dsf, mobile: true, screenWidth: g.w, screenHeight: g.h,
        screenOrientation: g.w > g.h ? {type: 'landscapePrimary', angle: 90} : {type: 'portraitPrimary', angle: 0}}); await t.cdp.send('Emulation.setTouchEmulationEnabled', {enabled: true, maxTouchPoints: 5}); } await t.settle(); };
    t.turn = async form => { t.form = form; t.size = FORMS[form]; t.kit = FORMS[form].kit; await metrics(form, false); };
    t.keyboard = up => metrics(t.form, up);
    t.resize = async (width, height) => { await p.setViewportSize({width, height}); await t.settle(); };

    /* AN ANSWER HELD BACK, OR LOST: const h = t.holdAnswer(/POST .*api\/answer/); ...; await h.go().  The server is asked
       when it is let go; early: it is asked at once, and only its answer waits.  lose: 'before' the server heard it, or
       'after' it did what it was asked. */
    t.holdAnswer = (re, {early = false, lose = ''} = {}) => { let open; const h = {re, seen: 0, open: true, lose, early: early || lose === 'after', gate: new Promise(g => { open = g; })}; holding.push(h);
      h.go = async () => { h.open = false; open(); await t.settle(); }; return h; };

    if (cover) await Promise.all([p.coverage.startJSCoverage({resetOnNavigation: false}), p.coverage.startCSSCoverage({resetOnNavigation: false})]);
    if (o.open) await t.open(o.open === true ? sc.open : o.open);
    await test.fn(t);
  } catch (e) { out.push({name: 'the test ran to its end', ok: false, seen: String(e.stack || e).split('\n').slice(0, 6).join('\n')}); }
  for (const h of [...holding]) if (h.open) await h.go().catch(() => {});
  if (cover) {
    out.cover = (await line.say({do: 'covered'})).lines || {};
    const file = u => { const at = Object.keys(HERE).find(k => u.startsWith(BASE + k)); return at && HERE[at] + u.slice(BASE.length + at.length).split('?')[0]; };
    for (const e of await t.page.coverage.stopCSSCoverage()) if (file(e.url)) out.cover[file(e.url)] = e.ranges.map(r => [r.start, r.end]);
    for (const e of await t.page.coverage.stopJSCoverage()) if (file(e.url)) {
      const ran = new Uint8Array(e.source.length), rs = e.functions.flatMap(f => f.ranges).sort((a, b) => a.startOffset - b.startOffset || b.endOffset - a.endOffset), all = [];
      for (const r of rs) ran.fill(r.count ? 1 : 0, r.startOffset, r.endOffset);
      for (let i = 0; i < ran.length;) { if (!ran[i]) { i++; continue; } let j = i; while (ran[j]) j++; all.push([i, j]); i = j; }
      out.cover[file(e.url)] = all;
    }
  }
  const c = checker(out);
  c.eq(away, [], 'the page asked no other computer');
  const end = await line.say({do: 'end'}).catch(e => ({printed: String(e)}));
  c.eq(end.printed || end.failed || '', '', 'the server printed no traceback');
  c.eq(errors.filter(e => !(o.expect || []).some(x => x.test(e))), [], 'the page threw and logged no error');
  over = true;
  await ctx.close().catch(() => {});
  await line.turn.catch(() => {});
  line.close();
  return out;
}

/* THE APP'S BRIDGE: tests/app_bridge.js, the launcher's own stand-in, answered here (t.app: what the test sets) */
async function bridge(ctx, t) {
  const app = t.app = {calls: [], files: [], free: 16 * 1024 ** 3, network: 'wifi', sync: 'open-only', saved: []};
  await ctx.exposeBinding('__parsehLauncher', (_src, method, args) => {
    app.calls.push({method, args: args.map(a => typeof a === 'string' && a.length > 200 ? a.length + ' characters' : a)});
    switch (method) {
      case 'deviceId': return 'smart-device';
      case 'version': return 'launcher';
      case 'backgroundSync': return app.sync;
      case 'setBackgroundSync': return app.sync = args[0];
      case 'busy': case 'idle': case 'pickFile:chosen': return true;
      case 'notify': return {shown: true};
      case 'freeSpace': return app.free;
      case 'network': return app.network;
      case 'scanCode': return app.scan || null;
      case 'save': case 'share': app.saved.push({name: args[0], type: args[1], bytes: atob(args[2] || '').length}); return {saved: true, shared: true, path: '/downloads/' + args[0]};
      case 'pickFile': return app.files.length ? {queued: true, files: app.files.splice(0)} : {queued: false};
      default: throw Error('the bridge has no ' + method);
    }
  });
  await ctx.addInitScript({content: 'window.__parsehLauncherConfig = {"deviceId":"smart-device","version":"launcher","headless":true,"translator":null};\n' + await Deno.readTextFile(ROOT + '/tests/app_bridge.js')});
  t.back = async () => { await t.page.evaluate(() => window.__parsehLauncherPage ? __parsehLauncherPage.back() : null); await t.settle(); };
  t.hide = async ({settle = true} = {}) => { await t.page.evaluate(() => __parsehLauncherPage.setHidden(true)); if (settle) await t.settle(); };
  t.resume = async ({settle = true} = {}) => { await t.page.evaluate(() => __parsehLauncherPage.setHidden(false)); if (settle) await t.settle(); };
}
