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

Deno.test('cleanup', async () => { await Deno.remove(HERE, {recursive: true}); });
