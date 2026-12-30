// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP LAUNCHER'S HARNESS (docs/app.md, "How to run the launcher"): a device -- Parseh as the Android app will
   start it -- in a tree of its own, and a Chromium page emulating the device in front of it.  Internal: under tests/,
   which no release carries, and reachable from no Parseh page.  tests/applauncher/launch.mjs is the owner's window onto it
   (headed, with a panel); the suites import this module and use it headless, so what the owner looks at and what
   the tests measure are one setup.

     const dev = await startDevice({form: 'phone', tree: 'seeded', partner: false, limits: true, headless: true});
     dev.base, dev.key, dev.deviceId, dev.run (the run's folder: device/, partner/, downloads/)
     dev.page                    the device's page (the key cookie in before the first page, the bridge stand-in in)
     await dev.open('/m/books/') a page of the device, waited for
     await dev.turn('phone-sideways')       the form changed WITHOUT reloading the page, as Android turns it
     await dev.keyboard(true)    the viewport shrunk by the keyboard's share for the form; false gives it back
     await dev.insets(true)      the safe-area insets of a notch and a gesture bar (CDP), false to remove them
     await dev.fontScale(1.3)    the system font scale (the default font sizes, as a WebView's text zoom does)
     await dev.back()            ParsehPage.onBack(), else history.back()
     await dev.background() / dev.resume()  visibilitychange (+ ParsehPage.onResume())
     await dev.killBySystem()    the server killed (SIGKILL) and started again, the same page reopened
     await dev.shots(dir, name)  the page as it is now, in every form, one PNG each
     await dev.pair()            paired with the partner by its payload (needs partner: true)
     dev.setFree(bytes)          what ParsehApp.freeSpace() answers (16 GB by default)
     dev.partnerAway() / dev.partnerBack()  SIGSTOP / SIGCONT
     await dev.addComputer('computer-b')  another computer beside the partner (b.port, b.post, b.away, b.back, b.stop)
     dev.limitsLog()             what the device's server ran or was refused (tests/app_limits.py)
     dev.calls                   every call made to the bridge stand-in, in order
     await dev.close()           everything stopped, and the run's folder removed unless keep: true

   The app mode is the environment's (the charter's contract, lib/appmode.py, lane 1A): PARSEH_APP=android,
   PARSEH_APP_KEY (a random key, 43 characters), PARSEH_APP_DEVICE, PARSEH_APP_NAME, PARSEH_APP_PORT.  Until 1A is merged the server
   ignores them, and the pages are today's mobile pages. */
import { chromium } from 'npm:playwright-core@1.52.0';
import https from 'node:https';
import { Buffer } from 'node:buffer';

export const ROOT = await Deno.realPath(new URL('../..', import.meta.url));
export const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));

/* THE FORMS (the brief, 2A's table).  w x h in CSS px; dsf: the device's density; kb: the share of the height the
   on-screen keyboard takes (phone sideways: ~150 px are left); ua: the WebView's own user agent, a tablet's without
   "Mobile", as Android's WebView sends it. */
const UA_PHONE = 'Mozilla/5.0 (Linux; Android 14; Pixel 8 Build/AP2A.240805.005; wv) AppleWebKit/537.36 ' +
                 '(KHTML, like Gecko) Version/4.0 Chrome/151.0.7922.34 Mobile Safari/537.36';
const UA_TABLET = 'Mozilla/5.0 (Linux; Android 14; SM-X710 Build/UP1A.231005.007; wv) AppleWebKit/537.36 ' +
                  '(KHTML, like Gecko) Version/4.0 Chrome/151.0.7922.34 Safari/537.36';
export const FORMS = {
  'phone':           {w: 390,  h: 844,  dsf: 2.625, kb: 0.42, ua: UA_PHONE,  label: 'phone, upright'},
  'phone-sideways':  {w: 844,  h: 390,  dsf: 2.625, kb: 0.60, ua: UA_PHONE,  label: 'phone, sideways'},
  'tablet':          {w: 800,  h: 1280, dsf: 2,     kb: 0.33, ua: UA_TABLET, label: 'tablet, upright'},
  'tablet-sideways': {w: 1280, h: 800,  dsf: 2,     kb: 0.45, ua: UA_TABLET, label: 'tablet, sideways'},
  'split':           {w: 600,  h: 900,  dsf: 2,     kb: 0.38, ua: UA_TABLET, label: 'tablet, split screen'},
  // the owner's widths for a0.8.3 item 5 (tests/app_takebar.mjs): a small tablet upright, an iPad mini sideways;
  // `extra`: not among dev.shots' forms
  'tablet-768':      {w: 768,  h: 1024, dsf: 2,     kb: 0.33, ua: UA_TABLET, label: 'tablet, upright, 768', extra: true},
  'tablet-1133':     {w: 1133, h: 744,  dsf: 2,     kb: 0.45, ua: UA_TABLET, label: 'tablet, sideways, 1133', extra: true},
};
// a notch (or a camera hole) at the top edge as the device is held, and the gesture bar at the bottom edge
const INSETS = {upright: {top: 32, bottom: 24, left: 0, right: 0}, sideways: {top: 0, bottom: 24, left: 32, right: 0}};
const sideways = f => FORMS[f].w > FORMS[f].h;

function randomKey() {
  const b = crypto.getRandomValues(new Uint8Array(32));
  return btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
const hex = n => [...crypto.getRandomValues(new Uint8Array(n))].map(x => x.toString(16).padStart(2, '0')).join('');
async function which(name) {
  for (const d of (Deno.env.get('PATH') || '').split(':')) {
    try { const p = d + '/' + name; const s = await Deno.stat(p); if (s.isFile) return p; } catch (_) {}
  }
  return '';
}
async function py(args, opts = {}) {
  const out = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped', ...opts}).output();
  if (!out.success) throw Error(PY + ' ' + args.join(' ') + ':\n' + td.decode(out.stderr) + td.decode(out.stdout));
  return td.decode(out.stdout).trim();
}
async function exists(p) { try { await Deno.stat(p); return true; } catch (_) { return false; } }

/* AN INSTALL'S SERVER: a child process, its output kept, waited for.
   ITS PORT is bound by the process itself, first thing, and never let go until Parseh listens on it (tests/lib/
   bindfree.py, THE PORT HELD); server.port is known from then on ("{port}" in args and in env is that number), and a
   start again is on the same one.  Until a0.8.7 a port was opened, closed and hoped for: with suites side by side
   another could take it in between. */
export class Server {
  constructor(name, args, env, logPath, ready) {
    Object.assign(this, {name, args, env, logPath, ready});
  }
  async start() {
    this.spawnedAt = Date.now();       // when the process was asked for (tests/app_launch.mjs: a launch's zero)
    this.log = await Deno.open(this.logPath, {write: true, create: true, append: true});
    const portfile = this.logPath + '.port';
    await Deno.remove(portfile).catch(() => {});
    const bind = {PARSEH_BIND_HOLD: '1', ...(this.port ? {PARSEH_BIND_PORT: String(this.port)} : {})};
    this.proc = new Deno.Command(PY, {args: ['tests/lib/bindfree.py', portfile, ...this.args], cwd: ROOT,
      env: {...this.env, ...bind, APPDEV_PARENT: String(Deno.pid)}, stdout: 'piped', stderr: 'piped'}).spawn();
    for (const s of [this.proc.stdout, this.proc.stderr])
      (async () => { for await (const c of s) { try { await this.log.write(c); } catch (_) {} } })();
    this.exited = false;
    this.proc.status.then(() => { this.exited = true; });
    for (const t = Date.now();;) {
      if (this.exited) throw Error(this.name + ' stopped while starting: see ' + this.logPath);
      if (!this.port) this.port = Number(await Deno.readTextFile(portfile).catch(() => '')) || 0;
      if (this.port && await this.ready().catch(() => false)) return this;
      if (Date.now() - t > 90000) throw Error(this.name + ' did not start in 90 s: see ' + this.logPath);
      await sleep(300);
    }
  }
  signal(sig) { try { Deno.kill(this.proc.pid, sig); return true; } catch (_) { return false; } }
  async stop(sig = 'SIGTERM') {
    if (!this.proc || this.exited) return;
    this.signal('SIGCONT');
    this.signal(sig);
    const t = setTimeout(() => this.signal('SIGKILL'), 8000);
    await this.proc.status;
    clearTimeout(t);
    try { this.log.close(); } catch (_) {}
  }
}

/* A QUESTION TO A COMPUTER, whose certificate is its own: the suite's plain fetch, through a door of this process that asks
   it over TLS.  A program did it until a0.8.8 (tests/app_device.py post), 0.3 s and more each time; and the test's clock
   (tests/smart/under.mjs) stands while a program runs, so an answer that needed time to pass never came. */
let door = null;
const throughTls = (port, route, body) => new Promise((ok, no) => {
  const q = https.request({host: '127.0.0.1', port, path: route, method: 'POST', rejectUnauthorized: false, agent: false,
                           headers: {'Content-Type': 'application/json', 'Content-Length': body.length}}, r => {
    const got = []; r.on('data', b => got.push(b)); r.on('error', no);
    r.on('end', () => { clearTimeout(late); ok(new Response(Buffer.concat(got), {headers: {'x-status': String(r.statusCode)}})); });
  });
  const late = setTimeout(() => q.destroy(Error('no answer in 60 s')), 60000);
  q.on('error', e => { clearTimeout(late); no(e); });
  q.end(body);
});
async function askComputer(port, route, body) {
  if (!door) {
    door = Deno.serve({hostname: '127.0.0.1', port: 0, onListen() {}}, async q => {
      const u = new URL(q.url), [, at, path] = /^\/(\d+)(\/.*)$/.exec(u.pathname);
      return throughTls(Number(at), path + u.search, Buffer.from(await q.arrayBuffer())).catch(e => new Response(String(e.message || e), {status: 502}));
    });
    door.unref();
  }
  const r = await fetch(`http://127.0.0.1:${door.addr.port}/${port}${route}`, {method: 'POST', body: JSON.stringify(body)}), text = await r.text();
  if (!r.ok) throw Error(`the computer on ${port}, asked ${route}: ${text}`);
  let got; try { got = JSON.parse(text || '{}'); } catch (_) { got = text.slice(0, 2000); }
  return {status: Number(r.headers.get('x-status')), body: got};
}

/* startDevice(opts):
     form      'phone' | 'phone-sideways' | 'tablet' | 'tablet-sideways' | 'split'   (default 'phone')
     tree      'empty' | 'seeded' | 'copy:<path>'                                     (default 'seeded')
     partner   true: a second install beside it as a computer                         (default false)
     partnerEnv more of the computer's environment (tests/words_machine_pack.mjs: its translator)
     limits    true: the device's limits (PATH shims, no Python subprocess)            (default true)
     headless  true for suites; false opens a window                                   (default true)
     run       the run's folder (default run-<random> in TMPDIR)
     keep      true: the run's folder is left when closed                              (default false)
     browser   a Chromium already launched, to share (the gallery)
     log       function(line) for what happens (default: nothing) */
export async function startDevice(opts = {}) {
  const o = Object.assign({form: 'phone', tree: 'seeded', partner: false, limits: true, headless: true,
                           keep: false, log: () => {}}, opts);
  if (!FORMS[o.form]) throw Error('no such form: ' + o.form + ' (' + Object.keys(FORMS).join(', ') + ')');
  const home = Deno.env.get('HOME');
  const run = o.run || `${Deno.env.get('TMPDIR') || home + '/.cache/parseh-tests-tmp'}/run-${hex(4)}`;
  await Deno.mkdir(run + '/downloads', {recursive: true});
  const tree = run + '/device';
  const dev = {run, tree, downloads: run + '/downloads', calls: [], notices: [], said: [], form: o.form,
               keyboardUp: false, insetsOn: false, scale: 1, sync: 'open-only', queued: [], scans: [],
               free: 16 * 1024 ** 3};
  const say = line => { dev.said.push({at: Date.now(), line}); o.log(line); };

  // the run's state: the device's identity and key and the background-sync choice survive a restart
  const statePath = run + '/launcher-state.json';
  let state = {};
  try { state = JSON.parse(await Deno.readTextFile(statePath)); } catch (_) {}
  dev.deviceId = state.deviceId || 'launcher-' + hex(8);
  dev.key = state.key || randomKey();
  dev.sync = state.sync || 'open-only';
  const saveState = () => Deno.writeTextFile(statePath, JSON.stringify(
    {deviceId: dev.deviceId, key: dev.key, sync: dev.sync, tree: o.tree}, null, 1));
  await saveState();

  // the tree, made once
  if (!(await exists(tree + '/seeded.json'))) {
    say('making the device\'s tree (' + o.tree + ') in ' + tree);
    await py(['tests/app_device.py', 'build', tree, o.tree]);
  }
  dev.seeded = JSON.parse(await Deno.readTextFile(tree + '/seeded.json'));

  // the device's PATH: a shim folder with sh and the toybox commands, and none of what a device lacks
  const env = {...Deno.env.toObject()};
  for (const k of Object.keys(env)) if (/^(PARSEH_APP|APPDEV_)/.test(k)) delete env[k];
  delete env.PARSEH_LAUNCHER;               // the Windows launcher's (the updater): never this one
  Object.assign(env, {PARSEH_APP: 'android', PARSEH_APP_KEY: dev.key, PARSEH_APP_DEVICE: dev.deviceId,
    // the device's name, as the app gives Android's own (docs/app.md, the switch): never "localhost"
    PARSEH_APP_NAME: /^tablet/.test(o.form || '') ? 'Launcher tablet' : 'Launcher phone'});
  // the folder the app's share receiver writes into (docs/app.md, PARSEH_APP_INBOX): the app's own, outside the tree
  if (o.threads) env.APPDEV_THREADS = o.threads;      // tests/app_latency.mjs: SIGUSR1 dumps every thread there
  if (o.timeline) env.APPDEV_TIMELINE = o.timeline;   // tests/app_launch.mjs: every piece of the start's work, timed
  if (o.env) Object.assign(env, o.env);               // more of the device's environment, as a suite needs it
  dev.inbox = run + '/inbox';
  await Deno.mkdir(dev.inbox, {recursive: true});
  env.PARSEH_APP_INBOX = dev.inbox;
  if (o.limits) {
    const shims = run + '/shims';
    await py(['tests/app_limits.py', 'shims', shims]);
    env.PATH = shims;
    env.APPDEV_LIMITS = '1';
    env.APPDEV_OPENSSL = await which('openssl');
  }
  dev.limits = o.limits;
  env.PARSEH_APP_PORT = '{port}';
  const ready = async () => {
    dev.port = dev.server.port;
    dev.base = `http://127.0.0.1:${dev.port}`;
    const r = await fetch(dev.base + '/__ready', {headers: {Cookie: 'parseh_app_key=' + dev.key}});
    await r.body?.cancel();
    return r.ok;
  };
  dev.server = new Server('the device', ['tests/app_device.py', 'serve', tree, '{port}'], env,
                          run + '/device.log', ready);
  say('starting the device' + (o.limits ? ', under a device\'s limits' : ', limits OFF'));
  await dev.server.start();
  say('the device is on ' + dev.base);

  // A COMPUTER beside the device (tests/app_device.py partner), over TLS, send and accept on, in <run>/<name>/, with
  // the environment of a computer (no app mode, no device limits); `env` adds to it
  const computers = [];
  async function computer(name, label, env = {}) {
    const cenv = {...Deno.env.toObject()};
    for (const k of Object.keys(cenv)) if (/^(PARSEH_APP|APPDEV_)/.test(k)) delete cenv[k];
    delete cenv.PARSEH_LAUNCHER;
    Object.assign(cenv, env);
    const folder = run + '/' + name;
    const post = (route, body = {}) => askComputer(server.port, route, body);
    const server = new Server(label, ['tests/app_device.py', 'partner', folder, '{port}'], cenv, run + '/' + name + '.log',
                              async () => (await post('/settings/api/devices/state')).status === 200);
    say('starting ' + label + ' (a computer)');
    await server.start();
    const port = server.port;
    say(label + ' is on https://127.0.0.1:' + port);
    computers.push(server);
    return {name, port, base: 'https://127.0.0.1:' + port, tree: folder, server, post,
            away: () => server.signal('SIGSTOP'), back: () => server.signal('SIGCONT'), stop: sig => server.stop(sig)};
  }
  // the partner: the first such computer (partnerEnv: its own environment, as a suite needs it)
  if (o.partner) {
    const c = await computer('partner', 'the partner', o.partnerEnv || {});
    dev.partner = c.server;
    dev.partnerPort = c.port;
    dev.partnerPost = c.post;
  }
  const partnerPost = (route, body = {}) => dev.partnerPost(route, body);
  /* ANOTHER COMPUTER, a second partner (tests/devices_sync_outcome.mjs: computer B beside A):
       const b = await dev.addComputer('computer-b', {env})   b.port, b.base, b.tree, await b.post(route, body)
       b.away() / b.back()   SIGSTOP / SIGCONT        await b.stop()   (dev.close() stops it too)
     Not paired with anything: the suite pairs it, as a person would. */
  dev.addComputer = (name, {env = {}} = {}) => {
    if (!/^[a-z0-9-]+$/.test(name) || ['device', 'partner', 'downloads'].includes(name))
      throw Error('addComputer: a plain folder name of its own, not ' + JSON.stringify(name));
    return computer(name, name, env);
  };
  dev.devicePost = async (route, body = {}) => {
    const r = await fetch(dev.base + route, {method: 'POST', body: JSON.stringify(body),
      headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key}});
    const text = await r.text();
    let got; try { got = JSON.parse(text); } catch (_) { got = text; }
    return {status: r.status, body: got};
  };

  // the browser
  dev.ownBrowser = !o.browser;
  dev.browser = o.browser || await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'),
    // a fake microphone (3C's recorder: the whole path, MediaRecorder and all, without a real one); the
    // permission itself is the suite's to grant (context.grantPermissions(['microphone'])) or to refuse
    headless: o.headless, args: ['--use-fake-device-for-media-stream'].concat(o.headless ? [] : ['--window-position=40,40']),
    // the launcher stops everything itself on Ctrl-C (Playwright's own handler would exit at once, leaving the servers)
    handleSIGINT: false, handleSIGTERM: false, handleSIGHUP: false});
  const bridge = await Deno.readTextFile(ROOT + '/tests/app_bridge.js');

  /* A CONTEXT EMULATING ONE FORM, the key cookie in before the first page, as the app puts it into its WebView. */
  dev.newContext = async (form, {record = true} = {}) => {
    const f = FORMS[form];
    const ctx = await dev.browser.newContext({viewport: {width: f.w, height: f.h}, deviceScaleFactor: f.dsf,
      isMobile: true, hasTouch: true, userAgent: f.ua, locale: 'en-GB',
      acceptDownloads: true, screen: {width: Math.min(f.w, f.h), height: Math.max(f.w, f.h)}});
    await ctx.addCookies([{name: 'parseh_app_key', value: dev.key, url: dev.base},
                          {name: 'parseh_mode', value: 'mobile', url: dev.base}]);
    await ctx.exposeBinding('__parsehLauncher', (source, method, args) => bridgeCall(source, method, args, record));
    await ctx.addInitScript({content: 'window.__parsehLauncherConfig = ' + JSON.stringify(
      {deviceId: dev.deviceId, version: 'launcher', headless: o.headless,
       // the app's translator, only where a suite asks for it (docs/app.md, "The app's translator")
       translator: dev.translator || null}) + ';\n' + bridge});
    return ctx;
  };
  dev.newPage = async (form) => {
    const ctx = await dev.newContext(form);
    const page = await ctx.newPage();
    page.errors = [];
    page.on('pageerror', e => page.errors.push(e.message));
    await touchOn(page);
    return page;
  };
  async function touchOn(page) {
    // Chromium drops the touch emulation when a screenshot resizes the page (tests/mobile_mode.mjs): said again
    page.cdp = page.cdp || await page.context().newCDPSession(page);
    await page.cdp.send('Emulation.setTouchEmulationEnabled', {enabled: true, maxTouchPoints: 5});
  }
  dev.touchOn = touchOn;

  /* THE BRIDGE'S CALLS (tests/app_bridge.js), each written down. */
  async function bridgeCall(source, method, args, record) {
    const at = Date.now();
    const entry = {at, method, args: summarise(method, args), url: source.page ? source.page.url() : ''};
    if (record) dev.calls.push(entry);
    try {
      const out = await answer(source, method, args);
      entry.answer = summarise('answer', out);
      if (record) say('ParsehApp.' + method + '(' + entry.args + ') -> ' + entry.answer);
      return out;
    } catch (e) {
      entry.error = e.message;
      if (record) say('ParsehApp.' + method + ' failed: ' + e.message);
      throw e;
    }
  }
  function summarise(method, v) {
    if (method === 'save' || method === 'share')
      return JSON.stringify([v[0], v[1], (v[2] || '').length + ' base64 chars'].concat(v.slice(3)));
    const s = JSON.stringify(v);
    return s && s.length > 300 ? s.slice(0, 300) + '…' : String(s);
  }
  async function answer(source, method, args) {
    switch (method) {
      case 'deviceId': return dev.deviceId;
      case 'version': return 'launcher';
      case 'backgroundSync': return dev.sync;
      case 'setBackgroundSync':
        if (!['hourly-wifi', 'hourly-any', 'open-only'].includes(args[0])) throw Error('not a choice: ' + args[0]);
        dev.sync = args[0];
        await saveState();
        return dev.sync;
      case 'busy': case 'idle': return true;
      case 'notify':
        dev.notices.push({at: Date.now(), title: args[0], text: args[1], link: args[2]});
        return {shown: true};
      case 'save': case 'share': {
        const name = String(args[0] || 'file').replace(/[\/\\\0]/g, '_').replace(/^\.+/, '_') || 'file';
        let path = dev.downloads + '/' + name;
        for (let n = 2; await exists(path); n++) path = dev.downloads + '/' + name.replace(/(\.[^.]*)?$/, ` (${n})$1`);
        const bin = atob(args[2] || '');
        const bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        await Deno.writeFile(path, bytes);
        dev.notices.push({at: Date.now(), title: method === 'save' ? 'Saved' : 'Shared',
                          text: `${name} (${args[1] || 'no type'}, ${bytes.length} bytes) written to ${path}` +
                                (args[3] ? ' with the text: ' + args[3] : '')});
        return method === 'save' ? {saved: true, path} : {shared: true, path};
      }
      case 'pickFile':
        // a suite queued files (dev.queueFiles): those; otherwise the page opens the computer's own chooser
        if (dev.queued.length) {
          const files = dev.queued.splice(0);
          const out = [];
          for (const p of files) {
            const data = await Deno.readFile(p);
            let s = '';
            for (let i = 0; i < data.length; i += 0x8000) s += String.fromCharCode(...data.subarray(i, i + 0x8000));
            out.push({name: p.split('/').pop(), type: '', data: btoa(s)});
          }
          return {queued: true, files: out};
        }
        return {queued: false};
      case 'pickFile:chosen': return true;
      case 'saveUrl': {
        // the app reads the server's own file with the key and writes it where the person chooses: streamed,
        // never through the page (a 1.3 GB backup cannot cross a WebView's bridge as text)
        const path = String(args[0] || '');
        if (!path.startsWith('/')) throw Error('saveUrl takes a path of this server: ' + path);
        const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
        if (!r.ok) { await r.body?.cancel(); throw Error('HTTP ' + r.status + ' for ' + path); }
        const cd = r.headers.get('Content-Disposition') || '';
        const m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="?([^";]+)"?/i.exec(cd);
        let name = String(args[1] || '') || (m ? decodeURIComponent(m[1]) : path.split('/').filter(Boolean).pop() || 'file');
        name = name.replace(/[\/\\\0]/g, '_').replace(/^\.+/, '_') || 'file';
        let out = dev.downloads + '/' + name;
        for (let n = 2; await exists(out); n++) out = dev.downloads + '/' + name.replace(/(\.[^.]*)?$/, ` (${n})$1`);
        const f = await Deno.open(out, {write: true, create: true, truncate: true});
        let size = 0;
        for await (const c of r.body) { size += c.length; await f.write(c); }
        f.close();
        dev.notices.push({at: Date.now(), title: 'Saved', text: `${name} (${size} bytes, streamed from ${path}) written to ${out}`});
        return {saved: true, path: out, name, size};
      }
      case 'freeSpace': return dev.free;
      case 'network': return dev.network;       // a0.7.1 4A: 'wifi' | 'metered' | 'none' (dev.setNetwork)
      case 'scanCode': {
        // a payload pasted in the panel (or given by a suite: dev.scans), else the partner's own, as its page shows it
        if (dev.scans.length) return dev.scans.shift();
        if (dev.partner && !dev.awaitPaste) {
          const got = await partnerPost('/settings/api/devices/pair-start');
          if (got.status === 200 && got.body.qr) return got.body.qr;
        }
        if (o.headless) return null;
        return await new Promise(resolve => { dev.scanWaiting = resolve; });
      }
      default: throw Error('the bridge has no ' + method);
    }
  }
  dev.queueFiles = paths => { dev.queued.push(...paths); };
  dev.setFree = bytes => { dev.free = bytes; };
  dev.network = 'wifi';
  dev.setNetwork = kind => { dev.network = kind; };
  dev.paste = text => {
    if (dev.scanWaiting) { const r = dev.scanWaiting; dev.scanWaiting = null; r(text || null); return true; }
    dev.scans.push(text);
    return false;
  };

  dev.page = await dev.newPage(o.form);
  dev.open = async (path, waitUntil = 'load') => {
    await dev.page.goto(dev.base + path, {waitUntil, timeout: 60000});
    return dev.page;
  };

  /* WHAT ANDROID DOES TO THE PAGE */
  async function metrics() {
    const f = FORMS[dev.form];
    const h = dev.keyboardUp ? Math.round(f.h * (1 - f.kb)) : f.h;
    await dev.page.setViewportSize({width: f.w, height: h});
    // the orientation the screen reports (screen.orientation, the (orientation) media query follows the viewport)
    await dev.page.cdp.send('Emulation.setDeviceMetricsOverride', {width: f.w, height: h, deviceScaleFactor: f.dsf,
      mobile: true, screenWidth: f.w, screenHeight: f.h,
      screenOrientation: sideways(dev.form) ? {type: 'landscapePrimary', angle: 90}
                                            : {type: 'portraitPrimary', angle: 0}});
    await touchOn(dev.page);
    if (dev.insetsOn) await applyInsets();
  }
  async function applyInsets() {
    const ins = dev.insetsOn ? INSETS[sideways(dev.form) ? 'sideways' : 'upright'] : {top: 0, bottom: 0, left: 0, right: 0};
    // Chromium can be told the safe-area insets (CDP, experimental): env(safe-area-inset-*) answers them
    try {
      await dev.page.cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: ins});
      dev.insetsHow = 'cdp';
    } catch (e) {
      dev.insetsHow = 'unsupported: ' + e.message;
    }
    return dev.insetsHow;
  }
  dev.turn = async form => {
    if (!FORMS[form]) throw Error('no such form: ' + form);
    dev.form = form;
    await metrics();
    say('turned to ' + FORMS[form].label + ' (' + FORMS[form].w + 'x' + FORMS[form].h + '), the page not reloaded');
  };
  dev.keyboard = async up => {
    dev.keyboardUp = !!up;
    await metrics();
    say(up ? 'the keyboard up: the page is ' + Math.round(FORMS[dev.form].h * (1 - FORMS[dev.form].kb)) + ' px high'
           : 'the keyboard down');
  };
  dev.insets = async on => {
    dev.insetsOn = !!on;
    const how = await applyInsets();
    say((on ? 'safe-area insets on (' + JSON.stringify(INSETS[sideways(dev.form) ? 'sideways' : 'upright']) + ')'
            : 'safe-area insets off') + ' -- ' + how);
  };
  dev.fontScale = async scale => {
    dev.scale = scale;
    // Android's font scale reaches a WebView as its text zoom: the default font sizes follow it
    await dev.page.cdp.send('Page.setFontSizes', {fontSizes: {standard: Math.round(16 * scale),
                                                              fixed: Math.round(13 * scale)}});
    say('font scale ' + scale);
  };
  dev.back = async () => {
    const r = await dev.page.evaluate(() => window.__parsehLauncherPage ? __parsehLauncherPage.back() : 'no bridge');
    say('back: ' + r);
    return r;
  };
  dev.background = async () => {
    const r = await dev.page.evaluate(() => __parsehLauncherPage.setHidden(true));
    say('to the background: ' + r);
    return r;
  };
  dev.resume = async () => {
    const r = await dev.page.evaluate(() => __parsehLauncherPage.setHidden(false));
    say('back to the foreground: ' + r);
    return r;
  };
  dev.killBySystem = async () => {
    const url = dev.page.url();
    say('stopped by the system: the server killed');
    await dev.server.stop('SIGKILL');
    await dev.server.start();
    await dev.page.goto(url, {timeout: 60000}).catch(e => say('reopening ' + url + ': ' + e.message));
    await touchOn(dev.page);
    say('started again; ' + url + ' reopened');
    return url;
  };
  dev.restartServer = async () => { await dev.server.stop(); await dev.server.start(); };

  /* THE PAGE AS IT IS NOW, IN EVERY FORM: the same address in one fresh page per form (state the page keeps on the
     server or in storage comes with it; what is only in this page's memory does not). */
  dev.shots = async (dir, name, prepare) => {
    await Deno.mkdir(dir, {recursive: true});
    const url = dev.page.url();
    const out = [];
    for (const form of Object.keys(FORMS).filter(f => !FORMS[f].extra)) {
      const p = await dev.newPage(form);
      try {
        await p.goto(url, {timeout: 60000});
        await settle(p);
        if (prepare) await prepare(p, form);
        const file = `${dir}/${name}--${form}.png`;
        await p.screenshot({path: file});
        out.push(file);
      } finally { await p.context().close(); }
    }
    say('screenshots of ' + url + ' in every form: ' + dir);
    return out;
  };

  /* THE PARTNER */
  /* a0.8.1: a device's first pairing ASKS what comes (docs/sync.md "Choosing what a device holds"); the suites
     written before it pair as a person who answers *Everything* -- dev.pair({ask: true}) leaves the question open */
  dev.pair = async (payload) => {
    let ask = false;
    if (payload && typeof payload === 'object') { ask = !!payload.ask; payload = payload.payload; }
    if (!dev.partner && !payload) throw Error('no partner to pair with (start with partner: true)');
    const qr = payload || (await partnerPost('/settings/api/devices/pair-start')).body.qr;
    const m = /^parseh-pair:\d+\?(.*)$/.exec(qr || '');
    if (!m) throw Error('not a pairing payload: ' + qr);
    const q = new URLSearchParams(m[1]);
    const address = dev.partner ? '127.0.0.1:' + dev.partnerPort : (q.get('at') || '').split(',')[0];
    const got = await dev.devicePost('/settings/api/devices/pair-enter',
                                     {code: q.get('code'), address, fingerprint: q.get('fp')});
    say('paired with ' + address + ': ' + got.status + ' ' + JSON.stringify(got.body).slice(0, 200));
    if (got.status === 200 && !ask) await dev.devicePost('/m/holds/api/mode', {mode: 'all'});
    return got;
  };
  /* SHARED INTO PARSEH, as the app's share receiver does it (docs/app.md, "Shared into Review later"): the
     file written into the inbox as <name>.parseh-later.json.part and renamed when whole, then the poke
     (POST /__later/inbox, with the key) and the toast the app would show -- or, with the server not
     running, the file left for the next start.  -> {toast, files, answered} */
  dev.share = async (bytes, name = 'shared') => {
    if (typeof bytes === 'string') bytes = new TextEncoder().encode(bytes);
    const base = String(name).replace(/\.parseh-later\.json$|\.json$/, '').replace(/[^A-Za-z0-9._-]+/g, '-').slice(0, 60) || 'shared';
    const file = `${dev.inbox}/${Date.now()}-${hex(3)}-${base}.parseh-later.json`;
    if (bytes.length > 2 * 1024 * 1024) {
      const toast = 'That file is too big for Review later (at most 2 MB)';
      dev.notices.push({at: Date.now(), title: 'Toast', text: toast});
      return {toast, files: [], answered: false};
    }
    await Deno.writeFile(file + '.part', bytes);
    await Deno.rename(file + '.part', file);
    let toast, files = [], answered = false;
    try {
      const r = await fetch(dev.base + '/__later/inbox', {method: 'POST', body: '',
        headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key}});
      const j = await r.json();
      answered = r.ok;
      files = (j && j.files) || [];
      const mine = files.find(f => file.endsWith('/' + f.name)) || files[files.length - 1];
      toast = !mine ? 'Saved for Review later; Parseh adds it when it next opens'
            : mine.ok ? (mine.added ? `Added to Review later: ${mine.added} from ${mine.source.name}`
                                    : `Already in Review later: ${mine.ignored} from ${mine.source.name}`)
            : mine.error;
    } catch (_) {
      toast = 'Saved for Review later; Parseh adds it when it next opens';
    }
    dev.notices.push({at: Date.now(), title: 'Toast', text: toast});
    say('shared into Parseh: ' + file.split('/').pop() + ' -- ' + toast);
    return {toast, files, answered};
  };
  dev.partnerAway = () => { const ok = dev.partner && dev.partner.signal('SIGSTOP'); say('the partner away (SIGSTOP)'); return ok; };
  dev.partnerBack = () => { const ok = dev.partner && dev.partner.signal('SIGCONT'); say('the partner back (SIGCONT)'); return ok; };

  dev.limitsLog = async () => {
    try {
      return (await Deno.readTextFile(tree + '/limits.log')).trim().split('\n').filter(Boolean).map(l => JSON.parse(l));
    } catch (_) { return []; }
  };

  dev.close = async () => {
    try { if (dev.ownBrowser) await dev.browser.close(); else await dev.page.context().close(); } catch (_) {}
    await dev.server.stop();
    for (const c of computers) await c.stop();
    if (!o.keep) await Deno.remove(run, {recursive: true}).catch(() => {});
  };
  return dev;
}

/* A PAGE SETTLED: loaded, its fonts in, the network quiet for a moment (a page that never goes quiet is taken as
   it is after `quiet` ms: a mobile page's worker filling its caches keeps it busy for minutes). */
export async function settle(page, quiet = 3000) {
  await page.waitForLoadState('load').catch(() => {});
  await page.waitForLoadState('networkidle', {timeout: quiet}).catch(() => {});
  await page.evaluate(() => document.fonts && document.fonts.ready).catch(() => {});
  await sleep(250);
}
