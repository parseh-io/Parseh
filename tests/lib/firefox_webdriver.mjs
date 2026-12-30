// SPDX-License-Identifier: GPL-3.0-or-later
// A real Firefox, driven over WebDriver (geckodriver), for the suites of the Parseh link extension
// (tests/parseh_link.mjs).  Never the owner's own Firefox profile: a fresh one in a temporary folder, gone
// at the end.  No sound reaches the speakers (media.cubeb.force_null_context).
//
// WHICH FIREFOX (a0.8.8): one that Playwright keeps, under ~/.cache/ms-playwright.  The computer's own only where
// PARSEH_TEST_SYSTEM_FIREFOX=1 says so, and no extension is ever put into that one.  Where neither is to be had, noFirefox() says
// so, launch() refuses, and who needs it is a check NOT RUN HERE.
//   FIREFOX_BIN   which one.  The computer's own, named here or reached by a link, needs the switch all the same.
//   GECKODRIVER   geckodriver.  Default: the one beside that binary, else `geckodriver`.
//
// www.youtube.com and parseh.example are answered by this machine (network.dns.localDomains): a suite
// serves its stand-in pages there, over https with a certificate of its own for YouTube's name, which
// WebDriver is told to accept.
const exists = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };

export function firefoxPaths() {
  let bin = '', own = false;
  try {
    const kept = Deno.realPathSync(Deno.env.get('HOME') + '/.cache/ms-playwright');
    const named = Deno.env.get('FIREFOX_BIN') || [...Deno.readDirSync(kept)].filter(d => /^firefox-\d+$/.test(d.name)).map(d => `${kept}/${d.name}/firefox/firefox`).filter(exists).sort().pop();
    if (named && Deno.realPathSync(named).startsWith(kept + '/')) bin = Deno.realPathSync(named);
  } catch (_) { /* no such folder, or no such file: none */ }
  if (!bin && Deno.env.get('PARSEH_TEST_SYSTEM_FIREFOX') === '1') {
    const snap = '/snap/firefox/current/usr/lib/firefox/firefox';       // (run outside the snap, whose confinement refuses a profile in a hidden folder)
    bin = Deno.env.get('FIREFOX_BIN') || (exists(snap) ? snap : 'firefox');
    own = true;
  }
  const gd = Deno.env.get('GECKODRIVER') ||
    (exists(bin.replace(/[^/]*$/, 'geckodriver')) && bin.includes('/') ? bin.replace(/[^/]*$/, 'geckodriver') : 'geckodriver');
  return {bin, gd, own};
}

/** Why no Firefox can be started here, or '' where one can. */
export const noFirefox = () => firefoxPaths().bin ? '' : "no Playwright Firefox under ~/.cache/ms-playwright, and the computer's own is started only with PARSEH_TEST_SYSTEM_FIREFOX=1";

const sleep = ms => new Promise(r => setTimeout(r, ms));

// bidi: true gives ff.bidi, the address of the session's WebDriver BiDi socket (its events: what the page asks for, its console)
export async function launch({prefs = {}, work, bidi = false} = {}) {
  const {bin, gd, own} = firefoxPaths();
  if (!bin) throw Error(noFirefox());
  const profRoot = work || await Deno.makeTempDir({prefix: 'parseh-ff-'});
  const drv = new Deno.Command(gd, {args: ['--port', '0', '--allow-system-access', '--profile-root', profRoot],
                                    stdout: 'piped', stderr: 'piped'}).spawn();
  // it takes a port of the system's choosing and says which: "Listening on 127.0.0.1:34507"
  const log = [];
  (async () => { for await (const c of drv.stdout.pipeThrough(new TextDecoderStream())) log.push(c); })();
  (async () => { for await (const c of drv.stderr.pipeThrough(new TextDecoderStream())) log.push(c); })();
  let base = '';
  for (const t = Date.now();;) {
    const m = base ? null : /Listening on 127\.0\.0\.1:(\d+)/.exec(log.join(''));
    if (m) base = `http://127.0.0.1:${m[1]}`;
    if (base) try { const r = await fetch(base + '/status'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() - t > 20000) throw Error('geckodriver did not start: ' + log.join(''));
    await sleep(100);
  }
  async function call(method, path, body) {
    const r = await fetch(base + path, {method, headers: {'Content-Type': 'application/json'},
                                       body: body === undefined ? undefined : JSON.stringify(body)});
    const j = await r.json();
    if (!r.ok) throw Error(`${method} ${path}: ${JSON.stringify(j.value).slice(0, 600)}`);
    return j.value;
  }
  const s = await call('POST', '/session', {capabilities: {alwaysMatch: {
    browserName: 'firefox', acceptInsecureCerts: true, ...(bidi ? {webSocketUrl: true} : {}),
    'moz:firefoxOptions': {binary: bin, args: ['-headless'], prefs: Object.assign({
      'network.dns.localDomains': 'www.youtube.com,parseh.example',
      'network.trr.mode': 5,
      'media.autoplay.default': 0,
      'media.autoplay.blocking_policy': 0,
      'media.cubeb.force_null_context': true,
      'extensions.webextensions.restrictedDomains': '',
      'browser.tabs.warnOnClose': false
    }, prefs)}}}});
  const sid = s.sessionId;
  const S = p => `/session/${sid}${p}`;
  const ff = {
    log, bidi: s.capabilities.webSocketUrl,
    call: (m, p, b) => call(m, S(p), b),
    async install(path) { if (own) throw Error("no extension is put into the computer's own Firefox"); return await call('POST', S('/moz/addon/install'), {path, temporary: true}); },
    async go(url) { await call('POST', S('/url'), {url}); },
    async js(script, ...args) { return await call('POST', S('/execute/sync'), {script, args}); },
    async jsAsync(script, ...args) { return await call('POST', S('/execute/async'), {script, args}); },
    async chrome(script, ...args) {
      await call('POST', S('/moz/context'), {context: 'chrome'});
      try { return await call('POST', S('/execute/sync'), {script, args}); }
      finally { await call('POST', S('/moz/context'), {context: 'content'}); }
    },
    async handles() { return await call('GET', S('/window/handles')); },
    async handle() { return await call('GET', S('/window')); },
    async newTab() { return (await call('POST', S('/window/new'), {type: 'tab'})).handle; },
    async to(handle) { await call('POST', S('/window'), {handle}); },
    async closeTab() { return await call('DELETE', S('/window')); },
    async find(css) { return Object.values(await call('POST', S('/element'), {using: 'css selector', value: css}))[0]; },
    async click(css) { const e = await ff.find(css); await call('POST', S(`/element/${e}/click`), {}); },
    async shot(path) { const b64 = await call('GET', S('/screenshot')); await Deno.writeFile(path, Uint8Array.from(atob(b64), c => c.charCodeAt(0))); },
    async waitFor(script, what, ms = 15000, ...args) {
      const t = Date.now();
      for (;;) {
        let v;
        try { v = await ff.js(script, ...args); } catch (e) { v = undefined; }
        if (v) return v;
        if (Date.now() - t > ms) throw Error('timed out waiting for ' + what);
        await sleep(100);
      }
    },
    async quit() {
      try { await call('DELETE', S('')); } catch (_) {}
      try { drv.kill('SIGTERM'); } catch (_) {}
      try { await drv.status; } catch (_) {}
      if (!work) { try { await Deno.remove(profRoot, {recursive: true}); } catch (_) {} }
    }
  };
  return ff;
}

// a certificate for www.youtube.com, made by openssl in `dir`
export async function youtubeCert(dir) {
  const key = `${dir}/yt.key`, crt = `${dir}/yt.crt`;
  const r = await new Deno.Command('openssl', {args: ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key,
    '-out', crt, '-days', '2', '-subj', '/CN=www.youtube.com', '-addext', 'subjectAltName=DNS:www.youtube.com'],
    stdout: 'null', stderr: 'piped'}).output();
  if (!r.success) throw Error('openssl: ' + new TextDecoder().decode(r.stderr));
  return {key: await Deno.readTextFile(key), cert: await Deno.readTextFile(crt)};
}

// a silent WAV of `secs` seconds (8 kHz, 8-bit mono): something a <video> can play, seek and pace
export function silentWav(secs) {
  const n = 8000 * secs, b = new Uint8Array(44 + n), v = new DataView(b.buffer);
  const w = (o, s) => [...s].forEach((c, i) => b[o + i] = c.charCodeAt(0));
  w(0, 'RIFF'); v.setUint32(4, 36 + n, true); w(8, 'WAVE'); w(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, 8000, true); v.setUint32(28, 8000, true); v.setUint16(32, 1, true); v.setUint16(34, 8, true);
  w(36, 'data'); v.setUint32(40, n, true); b.fill(128, 44);
  return b;
}

// a file answered with Range, as a media element asks for it
export function ranged(req, body, type) {
  const m = /bytes=(\d*)-(\d*)/.exec(req.headers.get('range') || '');
  if (!m) return new Response(body, {headers: {'content-type': type, 'accept-ranges': 'bytes'}});
  const a = m[1] ? +m[1] : 0, e = m[2] ? Math.min(+m[2], body.length - 1) : body.length - 1;
  return new Response(body.slice(a, e + 1), {status: 206, headers: {'content-type': type, 'accept-ranges': 'bytes',
    'content-range': `bytes ${a}-${e}/${body.length}`}});
}
