// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP LAUNCHER (docs/app.md, "How to run the launcher"): one command starts a device -- Parseh's server in the app
   mode, in a tree of its own, under a device's limits -- and a Chromium window emulating the device, with a panel
   beside it that does what Android does to a page.  Internal: under tests/, which no release carries, and reachable
   from no Parseh page.  The machinery is tests/lib/applaunch.mjs, which the suites use headless.

     deno run --allow-all tests/applauncher/launch.mjs [options]

     --form F        phone | phone-sideways | tablet | tablet-sideways | split        (phone)
     --tree T        empty | seeded | copy:<path>  (a copy, always)                    (seeded)
     --partner       a second install beside it, as a computer (send and accept on)
     --pair          and pair the device with it at once, by its payload
     --no-limits     the device's limits off (the PATH and the Python subprocess)
     --door          let one real phone or tablet in over the Wi-Fi/VPN, for this run only
     --door-host IP  the address the door binds (default: this computer's first LAN address)
     --run DIR       the run's folder (reused if it holds a run kept before); --keep keeps it at the end
     --open PATH     the first page (/)
     --headless      no window (a quick look: the panel's address is printed)

   Ctrl-C (or closing the device's window) stops everything; the run's folder is removed unless --keep. */
import { startDevice, FORMS, PY, ROOT, freePort } from '../lib/applaunch.mjs';

const A = Deno.args;
const has = n => A.includes(n);
const arg = (n, d) => { const i = A.indexOf(n); return i >= 0 && i + 1 < A.length ? A[i + 1] : d; };
if (has('--help') || has('-h')) {
  console.log((await Deno.readTextFile(new URL(import.meta.url))).split('*/')[0].replace(/^[^]*?\/\* /, ''));
  Deno.exit(0);
}
const td = new TextDecoder();
const log = [];
const say = line => { const s = new Date().toTimeString().slice(0, 8) + '  ' + line; log.push(s); console.log(s); };

const dev = await startDevice({form: arg('--form', 'phone'), tree: arg('--tree', 'seeded'), partner: has('--partner') || has('--pair'),
                               limits: !has('--no-limits'), headless: has('--headless'), keep: has('--keep'),
                               run: arg('--run', undefined), log: say});
let closing = false;
async function shutdown(why) {
  if (closing) return;
  closing = true;
  say('stopping (' + why + ')');
  try { if (door) await door.stop(); } catch (_) {}
  try { await panel.shutdown(); } catch (_) {}
  await dev.close();
  say(has('--keep') ? 'the run is kept in ' + dev.run : 'the run\'s folder removed');
  Deno.exit(0);
}
Deno.addSignalListener('SIGINT', () => shutdown('Ctrl-C'));
Deno.addSignalListener('SIGTERM', () => shutdown('SIGTERM'));
dev.browser.on('disconnected', () => shutdown('the browser was closed'));
dev.page.on('close', () => shutdown('the device\'s window was closed'));

if (has('--pair')) await dev.pair();

/* ---------------- THE DOOR FOR A REAL DEVICE: a proxy the launcher owns, bound to the LAN (or VPN) address only
   while it runs.  A one-time link puts the key in as a cookie (and the mobile mode); every other request without the
   key is refused here.  The Host (and Origin, Referer) are rewritten to the device's loopback address, which is what
   lib/localhttp.py's guard and lib/crosssite.py expect of the app's own WebView. */
let door = null;
function lanAddress() {
  const want = arg('--door-host', '');
  if (want) return want;
  const all = Deno.networkInterfaces().filter(i => i.family === 'IPv4' && !i.address.startsWith('127.'));
  const lan = all.find(i => /^(192\.168|10\.|172\.(1[6-9]|2\d|3[01])\.)/.test(i.address)) || all[0];
  return lan ? lan.address : '';
}
async function qrSvg(text) {
  const out = await new Deno.Command(PY, {args: ['-c', 'import sys; sys.path.insert(0, "lib"); import qrsvg; ' +
                                                 'print(qrsvg.svg(sys.argv[1], label="the launcher\'s one-time link"))', text],
                                          cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  return out.success ? td.decode(out.stdout) : '';
}
async function openDoor() {
  if (door) return door;
  const host = lanAddress();
  if (!host) throw Error('this computer has no LAN address (give one with --door-host)');
  const port = Number(arg('--door-port', 0)) || freePort();
  const token = [...crypto.getRandomValues(new Uint8Array(16))].map(x => x.toString(16).padStart(2, '0')).join('');
  const origin = `http://${host}:${port}`;
  const st = {host, port, token, spent: false, link: `${origin}/__launcher/enter?t=${token}`, served: 0, refused: 0};
  st.qr = await qrSvg(st.link);
  const hasKey = req => (req.headers.get('cookie') || '').split(/;\s*/).includes('parseh_app_key=' + dev.key);
  const server = Deno.serve({hostname: host, port, onListen() {}}, async (req) => {
    const u = new URL(req.url);
    if (u.pathname === '/__launcher/enter') {
      if (st.spent || u.searchParams.get('t') !== token) {
        st.refused++;
        return new Response('This link has been used, or is not this run\'s. Open a new one from the launcher.\n',
                            {status: 403});
      }
      st.spent = true;
      say('the door: a real device came in by the one-time link (' + (req.headers.get('user-agent') || '?').slice(0, 80) + ')');
      const h = new Headers({Location: '/?mode=mobile'});
      h.append('Set-Cookie', `parseh_app_key=${dev.key}; Path=/; HttpOnly; SameSite=Lax`);
      h.append('Set-Cookie', 'parseh_mode=mobile; Path=/; SameSite=Lax; Max-Age=31536000');
      return new Response(null, {status: 302, headers: h});
    }
    if (!hasKey(req)) {
      st.refused++;
      return new Response('This door is the Parseh launcher\'s: open its one-time link first.\n', {status: 403});
    }
    const h = new Headers(req.headers);
    h.delete('host');
    h.set('accept-encoding', 'identity');
    for (const k of ['origin', 'referer']) {
      const v = h.get(k);
      if (v) h.set(k, v.split(origin).join(dev.base));
    }
    try {
      const r = await fetch(dev.base + u.pathname + u.search, {method: req.method, headers: h, redirect: 'manual',
        body: ['GET', 'HEAD'].includes(req.method) ? undefined : req.body});
      const rh = new Headers(r.headers);
      const loc = rh.get('location');
      if (loc) rh.set('location', loc.split(dev.base).join(origin));
      st.served++;
      return new Response(r.body, {status: r.status, statusText: r.statusText, headers: rh});
    } catch (e) {
      return new Response('The device\'s server did not answer: ' + e.message + '\n', {status: 502});
    }
  });
  st.stop = () => server.shutdown();
  door = st;
  say('the door is open on ' + origin + ' -- one-time link: ' + st.link);
  return st;
}
async function closeDoor() {
  if (!door) return;
  await door.stop();
  say('the door is shut');
  door = null;
}
if (has('--door')) await openDoor();

/* ---------------- THE PANEL: a page of the launcher's own, never a Parseh page. */
const ACTIONS = {
  form: f => dev.turn(f),
  keyboard: () => dev.keyboard(!dev.keyboardUp),
  insets: () => dev.insets(!dev.insetsOn),
  font: s => dev.fontScale(Number(s) || 1),
  back: () => dev.back(),
  background: () => dev.background(),
  resume: () => dev.resume(),
  killed: () => dev.killBySystem(),
  shots: async () => {
    const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    const name = (new URL(dev.page.url()).pathname.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'hub');
    return (await dev.shots(dev.run + '/shots/' + stamp, name)).length + ' screenshots in ' + dev.run + '/shots/' + stamp;
  },
  pair: () => dev.pair(),
  away: () => dev.partnerAway(),
  back_partner: () => dev.partnerBack(),
  paste: text => dev.paste(text) ? 'the waiting scanCode() has it' : 'kept for the next scanCode()',
  cancelscan: () => dev.paste(null),
  open: path => dev.page.goto(path.startsWith('http') ? path : dev.base + path),
  door: () => door ? closeDoor() : openDoor(),
  reload: () => dev.page.reload(),
  // Share into Parseh…: a file chosen on the panel (its bytes as base64), or the sample
  share: async a => {
    const bytes = a && a.data ? Uint8Array.from(atob(a.data), c => c.charCodeAt(0))
                              : await Deno.readFile(ROOT + '/tests/fixtures/later-exchange/sample.parseh-later.json');
    return (await dev.share(bytes, (a && a.name) || 'sample.parseh-later.json')).toast;
  },
};
const panelHtml = await Deno.readTextFile(ROOT + '/tests/app_panel.html');
const panelPort = freePort();
const panel = Deno.serve({hostname: '127.0.0.1', port: panelPort, onListen() {}}, async (req) => {
  const u = new URL(req.url);
  if (u.pathname === '/') return new Response(panelHtml, {headers: {'content-type': 'text/html; charset=utf-8'}});
  if (u.pathname === '/state') {
    let url = '';
    try { url = dev.page.url(); } catch (_) {}
    const limits = await dev.limitsLog();
    return Response.json({
      base: dev.base, url, form: dev.form, forms: Object.fromEntries(Object.entries(FORMS).map(([k, f]) => [k, f.label])),
      keyboard: dev.keyboardUp, insets: dev.insetsOn, insetsHow: dev.insetsHow || '', scale: dev.scale,
      limits: dev.limits, refused: limits.filter(l => l.refused), ran: limits.filter(l => l.refused === false).length,
      partner: dev.partner ? {port: dev.partnerPort} : null, sync: dev.sync, scanWaiting: !!dev.scanWaiting,
      notices: dev.notices.slice(-30), calls: dev.calls.slice(-40), log: log.slice(-60),
      door: door ? {link: door.link, spent: door.spent, qr: door.qr, served: door.served, refused: door.refused} : null,
      run: dev.run, deviceId: dev.deviceId,
    });
  }
  if (u.pathname === '/act' && req.method === 'POST') {
    const {do: what, arg: a} = await req.json();
    if (!ACTIONS[what]) return Response.json({error: 'no such action'}, {status: 400});
    try {
      const r = await ACTIONS[what](a);
      return Response.json({ok: true, said: typeof r === 'string' ? r : ''});
    } catch (e) {
      say(what + ' failed: ' + e.message);
      return Response.json({ok: false, error: e.message});
    }
  }
  return new Response('not here', {status: 404});
});
const panelUrl = `http://127.0.0.1:${panelPort}/`;
say('the panel: ' + panelUrl);

await dev.page.goto(dev.base + arg('--open', '/'), {timeout: 60000});
if (!has('--headless')) {
  const pctx = await dev.browser.newContext({viewport: null});
  const p = await pctx.newPage();
  await p.goto(panelUrl);
}
say('ready -- Ctrl-C to stop');
