// SPDX-License-Identifier: GPL-3.0-or-later
/* THE START OF PARSEH, IN THE APP AND ON A COMPUTER: what a fresh Parseh reads before its first page (docs/responsive.md: each module
   costs a phone a wait), what waits for its first use, what it asks of the system about itself, and how its long work gives way to
   the pages.  Only a process begun anew can say it (app_programs/start.py); the rules are fn/app-work.py's.  (No server is asked.) */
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
