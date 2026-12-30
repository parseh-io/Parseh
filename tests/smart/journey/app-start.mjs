// SPDX-License-Identifier: GPL-3.0-or-later
/* THE START OF PARSEH, IN THE APP AND ON A COMPUTER: what a fresh Parseh reads before its first page (docs/responsive.md: each module
   costs a phone a wait), what waits for its first use, what it asks of the system about itself, and how its long work gives way to
   the pages.  Only a process begun anew can say it (app_programs/start.py); the rules are fn/app-work.py's.  And the app's own start:
   where it listens, whom it asks and what it prints, and that without its key it does not start. */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";
/* 153 of them when this was first held (320 before): one that pulls the studio or another heavy part back into the start shows here */
const MOST = 175, HEAVY = ['parseh_studio', 'htmlgen', 'mdparser', 'texgen', 'decks', 'deckroutes', 'webexport', 'texzip', 'notes', 'latexdraw', 'latexbatch', 'latexpage', 'skills', 'getanalysis',
  'analyzer', 'pymupdf', 'bundle', 'lookup', 'getstt', 'glossregion', 'chunker'];
const APP = {PARSEH_APP: 'android', PARSEH_APP_KEY: 'smart-test-key-0123456789abcdefghijklmnopqrs', PARSEH_APP_DEVICE: 'smart-device', PARSEH_APP_PORT: '8000'};

journey('app: what a start costs', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  await Promise.all([['the app', APP], ['a computer', {}]].map(async ([who, env]) => {
    const at = `${t.srv.tree}/${who.replace(' ', '-')}`; await Deno.mkdir(at);
    const mine = Object.fromEntries(Object.entries(Deno.env.toObject()).filter(([k]) => !k.startsWith('PARSEH_APP')));
    const r = await new Deno.Command(PY, {args: ['tests/smart/journey/app_programs/start.py', at], cwd: ROOT, clearEnv: true, env: {...mine, ...env}}).output(), text = b => new TextDecoder().decode(b);
    let s = null; try { s = JSON.parse(text(r.stdout).trim().split('\n').at(-1)); } catch { /* said below */ }
    if (!t.ok(r.code === 0 && s, `${who}: it starts`, text(r.stderr).slice(-900))) return;
    const app = who === 'the app';
    t.ok(s.read.length > 50 && s.read.length <= MOST, `${who}: it reads no more than ${MOST} modules`, s.read.length);
    t.eq(HEAVY.filter(m => s.read.includes(m)), [], `${who}: none of the heavy ones`);
    t.eq(s.later, [true, true, true], `${who}: the studio, its shelf and the decks wait for their first use`);
    t.eq(s.five, [Array(5).fill(7), Array(5).fill(7), [1], [1]], `${who}: asked for by five at once, each is read once and given whole to all`);
    t.eq(s.folders, [true, true, true], `${who}: the folders it names to sync before they are read are theirs`);
    t.eq(s['a tool'], ['process', 5, "argv ['a', '2', '5']\n", 'said\n'], `${who}: a tool runs in a second Python, where there is one`);
    t.eq(s.asked, app ? [] : ['hostname', 'tailscale', 'tailscale', 'tailscale'], app ? 'the app: it never asks the system what it is called' : 'a computer: it asks the system what it is called');
    if (app) t.eq(s.refused, [[6, 0], 'here', 1], 'the app: a second Python the system refuses is asked for once, and the tools run in this one for good');
    if (s['gives way']) t.eq([s['gives way'], s.is], [app ? [true, 19, 19] : [false, s.was, s.was], s.was], app ? 'the app: long work gives way to the pages, and so does what it starts' : 'a computer: long work keeps its place');
  }));
});

const KEYED = {...APP, PARSEH_APP_PORT: '{port}', PATH: '{tree}/bin', APPTEST_NO_SECOND_PYTHON: '1', PYTHONDONTWRITEBYTECODE: '1'}, there = p => Deno.stat(p).then(() => true, () => false);
/* the addresses something listens on at that port, as the kernel has them */
const listens = async port => { const out = [];
  for (const f of ['tcp', 'tcp6']) for (const row of (await Deno.readTextFile('/proc/net/' + f).catch(() => '')).split('\n').slice(1)) {
    const [, at, , state] = row.trim().split(/\s+/); if (state !== '0A' || parseInt(at.split(':').at(-1), 16) !== port) continue;
    const ip = at.split(':')[0]; out.push(ip.length === 8 ? ip.match(/../g).reverse().map(x => parseInt(x, 16)).join('.') : ip); }
  return out; };
journey('app: where it listens, and whom it asks', {install: {harness: 'tests/appmode_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/m/', env: KEYED, build: async tree => {
  await Deno.mkdir(tree + '/config', {recursive: true}); await Deno.mkdir(tree + '/bin');
  await Deno.writeTextFile(tree + '/config/network.json', JSON.stringify({lan: true, vpn: true}));                    // a store that asks for every address there is
  await Deno.writeTextFile(tree + '/bin/openssl', `#!/bin/sh\necho "$@" >> '${tree}/openssl-was-called'\nexit 1\n`, {mode: 0o755});
}}}, async t => {
  const ask = key => fetch(t.base + '/', {headers: key ? {Cookie: 'parseh_app_key=' + key} : {}}).then(async r => { await r.body?.cancel(); return r.status; });
  t.eq([await ask(APP.PARSEH_APP_KEY), await ask('')], [200, 403], 'it answers over plain http, and only who has the key');
  if (Deno.build.os === 'linux') t.eq(await listens(+new URL(t.base).port), ['127.0.0.1'], 'nobody but this device can reach it, whatever the settings ask for');
  await t.until('its start is over', async () => !(await (await fetch(t.base + '/__work', {headers: {Cookie: 'parseh_app_key=' + APP.PARSEH_APP_KEY}})).json()).busy);
  t.eq([await there(t.srv.tree + '/openssl-was-called'), await there(t.srv.tree + '/tls')], [false, false], 'it asked no openssl and made no certificate');
  t.eq(['serving', 'Ctrl-C', 'reachable from'].filter(w => t.srv.log().includes(w)), [], 'and it prints nothing for a console nobody sees');
  const env = {...Object.fromEntries(Object.entries(Deno.env.toObject()).filter(([k]) => !k.startsWith('PARSEH_APP')))}, text = b => new TextDecoder().decode(b);
  await Promise.all(['', 'too-short'].map(async (key, i) => {
    const at = `${t.srv.tree}/no-key-${i}`; await Deno.mkdir(at + '/config', {recursive: true});
    const r = await new Deno.Command(PY, {args: ['tests/appmode_harness.py', 'serve', at, '0'], cwd: ROOT, clearEnv: true, env: {...env, PARSEH_APP: 'android', ...(key ? {PARSEH_APP_KEY: key} : {})}, signal: AbortSignal.timeout(60000)}).output();
    t.ok(r.code !== 0 && r.signal === null && (text(r.stdout) + text(r.stderr)).includes('PARSEH_APP_KEY'), `${key ? 'with a key that is too short' : 'with no key'} it does not start, and says which`, [r.code, r.signal, text(r.stderr).slice(-300)]);
  }));
});
