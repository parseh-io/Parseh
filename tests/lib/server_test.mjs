// SPDX-License-Identifier: GPL-3.0-or-later
// The launcher's own tests (tests/lib/server.mjs, a0.8.7 tests rework B2).  Run:
//   PARSEH_PYTHON=… deno test --allow-all tests/lib/server_test.mjs
// Driven on tiny harnesses written here into a temporary folder (a plain http.server, one that writes into the
// checkout, one that never binds) and once on the real hub through tests/cardkit_harness.py.  The checkout guard
// is tests-py's tests/checkoutguard.py; where it is absent the launcher must SAY so, never pass in silence.
import * as S from './server.mjs';

function assertEquals(a, b, m = '') {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${m} got ${JSON.stringify(a)} want ${JSON.stringify(b)}`);
}
function assertMatch(s, re) { if (!re.test(s)) throw new Error(`${JSON.stringify(s)} does not match ${re}`); }
async function assertRejects(fn, has) {
  try { await fn(); } catch (e) { if (has && !String(e.message).match(has)) throw new Error(`rejected with ${JSON.stringify(e.message)}, wanted ${has}`); return e; }
  throw new Error('did not reject');
}
const exists = p => Deno.stat(p).then(() => true, () => false);

const ROOT = await Deno.realPath(new URL('../..', import.meta.url));
const HERE = await Deno.makeTempDir({prefix: 'parseh-server-test-'});
const PLAIN = HERE + '/plain_harness.py';
await Deno.writeTextFile(PLAIN, `import http.server, sys, os
tree, port = sys.argv[1], int(sys.argv[2])
open(os.path.join(tree, 'made-here.txt'), 'w').write('x')
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = ('tree=' + tree + ' port=' + str(self.server.server_address[1])).encode()
        self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
print('serving', flush=True)
http.server.ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
`);
const NEVER = HERE + '/never_harness.py';
await Deno.writeTextFile(NEVER, `import time\nprint('I bind nothing', flush=True)\ntime.sleep(60)\n`);
const FAILS = HERE + '/fails_harness.py';
await Deno.writeTextFile(FAILS, `import sys\nprint('no fixture', flush=True)\nsys.exit(1)\n`);
const READYH = HERE + '/ready_harness.py';
await Deno.writeTextFile(READYH, `import http.server, json, sys, threading
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b'hi')
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
print('starting up', flush=True)
print('READY ' + json.dumps({'port': srv.server_address[1], 'folder': 'f'}), flush=True)
for line in sys.stdin:
    cmd = json.loads(line)
    if cmd.get('bad'): print('ERR no such thing', flush=True)
    elif 'echo' in cmd: print('OK ' + json.dumps({'echo': cmd['echo']}), flush=True)
    else: print('OK', flush=True)
`);
const DIES = HERE + '/dies_harness.py';
await Deno.writeTextFile(DIES, `import sys\nprint('importing', flush=True)\nsys.exit(3)\n`);
const OWNERS = HERE + '/owners_port.py';
await Deno.writeTextFile(OWNERS, `import http.server\nhttp.server.HTTPServer(('127.0.0.1', 7655), http.server.BaseHTTPRequestHandler).serve_forever()\n`);

Deno.test('the server binds port 0 itself and the launcher reads the port back', async () => {
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false});
  try {
    assertEquals(s.port > 1024, true, 'a real port');
    const body = await (await fetch(s.base + '/')).text();
    assertEquals(body, `tree=${s.tree} port=${s.port}`, 'the server says the port it bound and the tree it was given');
    assertEquals(await exists(s.tree + '/made-here.txt'), true, 'the tree is the harness\'s');
    assertEquals(s.tree.startsWith(Deno.env.get('TMPDIR') || '/tmp'), true, 'under TMPDIR');
  } finally { await s.stop(); }
  assertEquals(await exists(s.tree), false, 'the tree is removed at the end');
});

Deno.test('two at once get two ports (no free-then-bind race)', async () => {
  const [a, b] = await Promise.all([1, 2].map(() => S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false})));
  try { assertEquals(a.port !== b.port && a.tree !== b.tree, true, 'apart'); }
  finally { await a.stop(); await b.stop(); }
});

Deno.test('build may be a function: it fills the tree before the server starts', async () => {
  let seen = null;
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false,
                                 build: async tree => { seen = tree; await Deno.writeTextFile(tree + '/built.txt', 'b'); }});
  try {
    assertEquals(seen, s.tree, 'the function was given the tree');
    assertEquals(await Deno.readTextFile(s.tree + '/built.txt'), 'b', 'what it wrote is there while it serves');
  } finally { await s.stop(); }
  const e = await assertRejects(() => S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false,
                                                     build: () => { throw new Error('no such fixture'); }}));
  assertMatch(e.message, /^FAIL: the build failed: no such fixture/);
});

Deno.test('a failed build of either kind leaves no tree and no work folder behind', async () => {
  const tmp = Deno.env.get('TMPDIR') || '/tmp';
  const ours = async () => { const n = []; for await (const d of Deno.readDir(tmp)) if (/^parseh-(suite|launch)-/.test(d.name)) n.push(d.name); return n.sort().join(); };
  const before = await ours();
  await assertRejects(() => S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false, build: () => { throw new Error('x'); }}));
  await assertRejects(() => S.startServer({harness: FAILS, args: [], guard: false, build: ['build']}), /failed/);
  assertEquals(await ours(), before, 'the temporary folders');
});

Deno.test("a harness that says READY {json}: its port and info, and commands on its stdin", async () => {
  const s = await S.startServer({harness: READYH, ready: 'READY', guard: false});
  try {
    assertEquals(s.info.folder, 'f', 'the READY line is srv.info');
    assertEquals(s.port, s.info.port, 'the port is the one it said');
    assertEquals(await (await fetch(s.base + '/')).text(), 'hi', 'it answers there');
    assertEquals(await s.send({echo: 5}), {echo: 5}, 'OK {json} is the answer');
    assertEquals(await s.send({}), null, 'a bare OK is null');
    await assertRejects(() => s.send({bad: true}), /^FAIL: the harness answered ERR no such thing/);
    assertMatch(s.log(), /starting up/);
  } finally { await s.stop(); }
  const e = await assertRejects(() => S.startServer({harness: DIES, ready: 'READY', guard: false, ms: 5000}));
  assertMatch(e.message, /ended \(code 3\) before it said READY[\s\S]*importing/);
});

Deno.test('a suite that exits without stop(): the server is killed and its folders removed all the same', async () => {
  const script = HERE + '/forgets.mjs';
  await Deno.writeTextFile(script, `import {startServer} from ${JSON.stringify(new URL('./server.mjs', import.meta.url).href)};
const s = await startServer({harness: ${JSON.stringify(PLAIN)}, args: ['{tree}', '{port}'], guard: false});
console.log(JSON.stringify({tree: s.tree, pid: s.proc.pid}));
if (Deno.args[0] === 'throw') throw new Error('the suite broke');
Deno.exit(1);
`);
  for (const how of ['exit', 'throw']) {
    const out = await new Deno.Command(Deno.execPath(), {args: ['run', '--allow-all', script, how], stdout: 'piped', stderr: 'piped'}).output();
    const said = new TextDecoder().decode(out.stdout).trim().split('\n').pop();
    const {tree, pid} = JSON.parse(said);
    assertEquals(out.code, 1, how + ': the suite still ends red');
    if (how === 'throw') assertMatch(new TextDecoder().decode(out.stderr), /the suite broke/);
    assertEquals(await exists(tree), false, how + ': the tree is removed');
    let alive = true;
    for (let i = 0; i < 50 && alive; i++) {
      try { Deno.kill(pid, 'SIGCONT'); await new Promise(r => setTimeout(r, 100)); } catch (_) { alive = false; }
    }
    assertEquals(alive, false, how + ': the server process is gone');
  }
});

Deno.test('a harness that never binds is a clear failure, with its log', async () => {
  const e = await assertRejects(() => S.startServer({harness: NEVER, args: [], guard: false, ms: 1500}));
  assertMatch(e.message, /never bound a port in 1500 ms/);
  assertMatch(e.message, /I bind nothing/);
});

Deno.test("the owner's ports are refused", async () => {
  const e = await assertRejects(() => S.startServer({harness: OWNERS, args: [], guard: false, ms: 5000}));
  assertMatch(e.message, /refused: 7655 is the owner's port/);
});

Deno.test('with the guard: a checkout written into is RED, naming the file; a clean one is said same', async () => {
  // a scratch checkout: a git repository with tests/checkoutguard.py taken from the real one when it is there
  const co = await Deno.makeTempDir({prefix: 'parseh-server-co-'});
  const run = (...a) => new Deno.Command('git', {args: ['-C', co, ...a], stdout: 'null', stderr: 'null',
    env: {GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@t', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@t'}}).output();
  await run('init', '-q');
  await Deno.mkdir(co + '/tests/lib', {recursive: true});
  const guard = ROOT + '/tests/checkoutguard.py';
  // first, no guard in the checkout: said, never a silent pass
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], root: co, guard: true});
  const r = await s.stop();
  assertEquals(r.checkout, 'unguarded', 'without the guard the launcher says so');
  assertMatch(r.said.join(' '), /checkoutguard\.py is not in this checkout/);
  if (await exists(guard)) await Deno.copyFile(guard, co + '/tests/checkoutguard.py');
  else {
    // tests-py's guard not merged here yet: a stand-in that keeps its protocol (save <file> / check <file>, exit 0
    // same, 1 changed, each path said) by git's own list of every file it ignores or does not track, and their bytes
    await Deno.writeTextFile(co + '/tests/checkoutguard.py', `import hashlib, json, os, subprocess, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def snap():
    out = subprocess.run(['git', '-C', root, 'ls-files', '-z', '--cached', '--others'], capture_output=True).stdout
    files = [f for f in out.decode().split('\\0') if f]
    return {f: hashlib.md5(open(os.path.join(root, f), 'rb').read()).hexdigest() for f in files if os.path.isfile(os.path.join(root, f))}
verb, path = sys.argv[1], sys.argv[2]
if verb == 'save':
    json.dump(snap(), open(path, 'w')); sys.exit(0)
a, b = json.load(open(path)), snap()
moved = sorted(set(a) ^ set(b) | {f for f in a if f in b and a[f] != b[f]})
print('\\n'.join(f + ': moved' for f in moved) or 'same'); sys.exit(1 if moved else 0)
`);
  }
  await Deno.writeTextFile(co + '/.gitignore', 'books/index.html\n');
  await run('add', '-A'); await run('commit', '-q', '-m', 'one');
  const clean = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], root: co, guard: true});
  assertEquals((await clean.stop()).checkout, 'same', 'nothing written');
  const WRITER = HERE + '/writer_harness.py';
  await Deno.writeTextFile(WRITER, (await Deno.readTextFile(PLAIN)).replace("open(os.path.join(tree, 'made-here.txt'), 'w').write('x')",
    `os.makedirs(os.path.join(${JSON.stringify(co)}, 'books'), exist_ok=True)\nopen(os.path.join(${JSON.stringify(co)}, 'books', 'index.html'), 'w').write('STALE')`));
  const dirty = await S.startServer({harness: WRITER, args: ['{tree}', '{port}'], root: co, guard: true});
  const e = await assertRejects(() => dirty.stop());
  assertMatch(e.message, /FAIL: the checkout changed while the server ran/);
  assertMatch(e.message, /books\/index\.html/);
  assertEquals(await exists(dirty.tree), false, 'its tree removed all the same');
  await Deno.remove(co, {recursive: true});
});

Deno.test('the real hub: tests/cardkit_harness.py on a port it bound itself', async () => {
  const s = await S.startServer({harness: 'tests/cardkit_harness.py', build: ['build', '{tree}'],
                                 args: ['serve', '{tree}', '{port}', '--no-ffmpeg'], ready: '/books/english/mini-en/reader/', ms: 90000, guard: false});
  try {
    const r = await fetch(s.base + '/books/english/mini-en/reader/');
    assertEquals(r.status, 200, 'the fixture book reader, served from the temporary tree');
    await r.body?.cancel();
    assertEquals(s.port !== 1 && s.port !== 7654 && s.port !== 7655, true, 'a port of its own');
  } finally { await s.stop(); }
});

// ---- lane 2 (a0.8.7 tests rework): a given port, a restart on the same port, pause/resume, stdout not piped, a program
const getText = async (base, path = '/') => (await (await fetch(base + path)).text());

Deno.test('a restart starts the server again on the SAME port, over the same tree, the log kept', async () => {
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false});
  try {
    const port = s.port, pid = s.proc.pid;
    await Deno.writeTextFile(s.tree + '/kept.txt', 'k');
    await s.restart();
    assertEquals(s.port, port, 'the same port');
    assertEquals(s.proc.pid !== pid, true, 'a new process');
    assertEquals(await getText(s.base), `tree=${s.tree} port=${port}`, 'it answers, over the same tree, on the same port');
    assertEquals(await exists(s.tree + '/kept.txt'), true, 'what the suite wrote in the tree is kept');
    await s.restart({signal: 'SIGKILL'});
    assertEquals([s.port, await getText(s.base)], [port, `tree=${s.tree} port=${port}`], 'after a SIGKILL too');
    assertMatch(s.log(), /restarted on \d+ after SIGKILL/);
  } finally { await s.stop(); }
  assertEquals(await exists(s.tree), false, 'the tree removed at the end');
});

Deno.test('down and up: the port refuses while it is down, for as long as the suite wants; up, it answers on the same port', async () => {
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false});
  try {
    const port = s.port;
    await assertRejects(() => s.up(), /not down/);
    await s.down();
    assertEquals(s.isDown(), true, 'it says it is down');
    let refused = false;
    try { await fetch(s.base + '/', {signal: AbortSignal.timeout(2000)}); } catch (e) { refused = !/timed? ?out|abort/i.test(String(e)); }
    assertEquals(refused, true, 'the port refuses at once (switched off, not silent)');
    await assertRejects(() => s.down(), /down already/);
    await assertRejects(() => s.restart(), /up\(\) starts it again/);
    assertEquals(await exists(s.tree), true, 'the tree is kept while it is down');
    await s.up();
    assertEquals([s.isDown(), s.port, await getText(s.base)], [false, port, `tree=${s.tree} port=${port}`], 'up again: the same port, the same tree');
    await s.down({signal: 'SIGKILL'});
    assertMatch(s.log(), /down on \d+ after SIGKILL/);
  } finally { await s.stop(); }
  assertEquals(await exists(s.tree), false, 'stop() ends a down one too, its tree removed');
});

Deno.test('up({env}): those variables for that one run, and gone at the next', async () => {
  const program = `import os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        b = os.environ.get('PARSEH_TEST_VERSION', 'none').encode(); self.send_response(200); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()`;
  const s = await S.startServer({program, args: ['{port}'], guard: false});
  try {
    const said = [await getText(s.base)];
    await s.down(); await s.up({env: {PARSEH_TEST_VERSION: 'a9.9.9'}}); said.push(await getText(s.base));
    await s.down(); await s.up(); said.push(await getText(s.base));
    assertEquals(said, ['none', 'a9.9.9', 'none'], 'the version of each run');
  } finally { await s.stop(); }
});

Deno.test('a READY harness cannot be restarted on its port: said, not tried', async () => {
  const s = await S.startServer({harness: READYH, ready: 'READY', guard: false});
  try { await assertRejects(() => s.restart(), /READY harness binds its own port/); await assertRejects(() => s.down(), /READY harness binds its own port/); }
  finally { await s.stop(); }
});

Deno.test('a given port: the server binds that port; the owner\'s and the low ones are refused before anything starts', async () => {
  // a port the system chose a moment ago, let go: the closest a test can come to "a port the suite knows is free"
  const a = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false});
  const p = a.port;
  await a.stop();
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false, port: p});
  try { assertEquals([s.port, await getText(s.base)], [p, `tree=${s.tree} port=${p}`], 'bound on the port given'); }
  finally { await s.stop(); }
  for (const bad of [7654, 7655, 80, 0, 70000])
    await assertRejects(() => S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false, port: bad}), /not a port a test server may be given/);
});

Deno.test('a given port already taken: a clear failure, with the log', async () => {
  const a = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false});
  try {
    await assertRejects(() => S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false, port: a.port, ms: 10000}),
                        new RegExp(`ended \\(code \\d+\\) before it bound port ${a.port}[\\s\\S]*Address already in use`));
  } finally { await a.stop(); }
});

Deno.test('pause and resume: a paused server answers nothing; back, it answers; stop() ends a paused one', async () => {
  const s = await S.startServer({harness: PLAIN, args: ['{tree}', '{port}'], guard: false});
  try {
    s.pause();
    const c = new AbortController(), t = setTimeout(() => c.abort(), 700);
    const r = await fetch(s.base + '/', {signal: c.signal}).then(x => x.text(), e => 'no answer: ' + e.name);
    clearTimeout(t);
    assertEquals(r, 'no answer: AbortError', 'paused: no answer in 0.7 s');
    s.resume();
    assertEquals(await getText(s.base), `tree=${s.tree} port=${s.port}`, 'resumed: it answers');
    s.pause();
  } finally {
    const t0 = Date.now();
    await s.stop();
    assertEquals(Date.now() - t0 < 4500, true, 'stop() of a paused server lets it go and ends it with SIGTERM, not the 5-s SIGKILL');
  }
});

Deno.test("stdout 'null': the server's stdout is not piped, its stderr still in the log; a READY harness refuses it", async () => {
  const LOUD = HERE + '/loud_harness.py';
  await Deno.writeTextFile(LOUD, `import http.server, sys
port = int(sys.argv[1])
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        sys.stdout.write('x' * 100000); sys.stdout.flush()      # more than a pipe holds: piped and unread, this would hang
        self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass
print('to stderr', file=sys.stderr, flush=True)
http.server.ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
`);
  const s = await S.startServer({harness: LOUD, args: ['{port}'], guard: false, stdout: 'null'});
  try {
    let piped = true;
    try { s.proc.stdout; } catch (_) { piped = false; }   // Deno throws on a stdout it was told not to pipe
    assertEquals(piped, false, 'no stdout pipe');
    for (let i = 0; i < 3; i++) assertEquals(await getText(s.base), 'ok', 'it answers, its stdout going nowhere');
    assertMatch(s.log(), /to stderr/);
    assertEquals(/xxxx/.test(s.log()), false, 'nothing of its stdout in the log');
  } finally { await s.stop(); }
  await assertRejects(() => S.startServer({harness: READYH, ready: 'READY', guard: false, stdout: 'null'}), /cannot be 'null'/);
  await assertRejects(() => S.startServer({harness: PLAIN, guard: false, stdout: 'inherit'}), /stdout is 'piped' or 'null'/);
});

Deno.test('a program given as its source runs as a harness: "{tree}" and "{port}" filled, its file in the work folder', async () => {
  const src = await Deno.readTextFile(PLAIN);
  const s = await S.startServer({program: src, args: ['{tree}', '{port}'], guard: false});
  try {
    assertEquals(await getText(s.base), `tree=${s.tree} port=${s.port}`, 'the inline program serves');
    assertEquals(await exists(s.tree + '/made-here.txt'), true, 'over the tree');
    await s.restart();
    assertEquals(await getText(s.base), `tree=${s.tree} port=${s.port}`, 'and restarts like a harness');
  } finally { await s.stop(); }
  await assertRejects(() => S.startServer({guard: false}), /a harness or a program/);
  await assertRejects(() => S.startServer({harness: PLAIN, program: src, guard: false}), /a harness or a program/);
});

Deno.test('the port held: bound before the harness is read, given to its server, the same one again', async () => {
  // the harness asks at its first line whether anybody else could take the port, and what the environment says
  const src = HERE + '/held_harness.py';
  await Deno.writeTextFile(src, `import http.server, json, os, socket, sys
port = int(sys.argv[1])
def taken():
    s = socket.socket()
    try: s.bind(('127.0.0.1', port))
    except OSError: return True
    finally: s.close()
    return False
said = {'taken': taken(), 'env': os.environ.get('MY_PORT'), 'port': port, 'left': [k for k in os.environ if k.startswith('PARSEH_BIND')]}
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = json.dumps({**said, 'server': self.server.server_address[1]}).encode()
        self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
`);
  const { Server } = await import('./applaunch.mjs');
  const one = n => { const s = new Server('held ' + n, [src, '{port}'], {MY_PORT: '{port}'}, HERE + `/held-${n}.log`,
    async () => { const r = await fetch(`http://127.0.0.1:${s.port}/`); s.answer = await r.json(); return true; }); return s; };
  const all = await Promise.all([1, 2, 3, 4, 5, 6].map(n => one(n).start()));
  try {
    assertEquals(new Set(all.map(s => s.port)).size, 6, 'six at once, six ports');
    for (const s of all)
      assertEquals(s.answer, {taken: true, env: String(s.port), port: s.port, left: [], server: s.port}, 'held from its first line');
    const was = all[0].port;
    await all[0].stop('SIGKILL');
    await all[0].start();
    assertEquals([all[0].port, all[0].answer.port, all[0].answer.taken], [was, was, true], 'started again on the same port, held again');
  } finally { for (const s of all) await s.stop(); }
});

Deno.test('the app launcher: a second computer beside the partner, its own folder and port, away and back, stopped by close()', async () => {
  const { startDevice } = await import('./applaunch.mjs');
  const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', headless: true});
  let b = null;
  try {
    b = await dev.addComputer('computer-b');
    assertEquals(b.port !== dev.partnerPort && b.port !== dev.port, true, 'a port of its own');
    assertEquals(b.tree, dev.run + '/computer-b', 'its folder in the run');
    assertEquals((await b.post('/settings/api/devices/state')).status, 200, 'it answers as a computer');
    assertEquals((await dev.partnerPost('/settings/api/devices/state')).status, 200, 'the partner still answers');
    // what comes back on its port to a line of plain text (a TLS server answers it at once: an alert, or it closes)
    const reply = async () => {
      const conn = await Deno.connect({hostname: '127.0.0.1', port: b.port});
      try {
        await conn.write(new TextEncoder().encode('GET / HTTP/1.0\r\n\r\n'));
        let t;
        const got = await Promise.race([conn.read(new Uint8Array(64)).then(n => n === null ? 'closed' : 'answered', () => 'closed'),
                                        new Promise(r => { t = setTimeout(() => r('nothing'), 1500); })]);
        clearTimeout(t);
        return got;
      } finally { try { conn.close(); } catch (_) { /* closed */ } }
    };
    assertEquals((await reply()) !== 'nothing', true, 'there: its port answers at once');
    b.away();
    assertEquals(await reply(), 'nothing', 'away (SIGSTOP): nothing comes back in 1.5 s');
    b.back();
    assertEquals((await b.post('/settings/api/devices/state')).status, 200, 'back (SIGCONT): it answers');
    for (const bad of ['partner', 'device', '../x', 'B'])
      await assertRejects(() => Promise.resolve().then(() => dev.addComputer(bad)), /a plain folder name/);
  } finally { await dev.close(); }
  assertEquals(b && b.server.exited, true, 'close() stopped the second computer too');
});

Deno.test('cleanup', async () => { await Deno.remove(HERE, {recursive: true}); });
