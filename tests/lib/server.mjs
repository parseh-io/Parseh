// SPDX-License-Identifier: GPL-3.0-or-later
/* THE BROWSER SUITES' ONE LAUNCHER (a0.8.7 tests rework, B2; TODOs/PROMPT-a0.8.7-tests-rework.md).  Internal: under
   tests/, which no release carries.  Its own tests: tests/lib/server_test.mjs.

     const srv = await startServer({
       harness: 'tests/cardkit_harness.py',              // any harness of tests/ (or a path)
       build:   ['build', '{tree}'],                      // optional: a first run of the harness, before it serves,
                                                          //   or an async function given the tree (a suite's own fixture)
       args:    ['serve', '{tree}', '{port}', '--no-ffmpeg'],
       ready:   '/books/',                                // GET until it answers at all (default '/')
       ms: 60000, env: {}, guard: true, keep: false});
     srv.port, srv.base ('http://127.0.0.1:<port>'), srv.tree, srv.log()
     const r = await srv.stop();   // {checkout: 'same' | 'unguarded', said: [...]}; THROWS when the checkout changed

   THE PORT is bound by the server itself: the harness runs under tests/lib/bindfree.py, which gives it 1 for
   "{port}" and turns the bind of port 1 into a bind of port 0, then writes the port the system chose.  No port is
   chosen before it is bound (the suites' freePort() closed a port and hoped), two runs can never take the same one,
   and 7654 / 7655 are refused.

   THE TREE is a new folder under TMPDIR, given as "{tree}" and as PARSEH_TEST_TREE; it is removed at stop() unless
   keep (or PARSEH_KEEP) is set.

   THE CHECKOUT is compared, whole, before the server starts and after it stops, by tests-py's tests/checkoutguard.py
   (`save <file>` / `check <file>`: every file git ignores or does not track, and the tracked ones, by their bytes).
   A change is a red that names each path.  Where the guard is not in the checkout, stop() answers 'unguarded' and
   says so: never a silent pass. */
import { until } from './check.mjs';

const ROOT = await Deno.realPath(new URL('../..', import.meta.url));
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const exists = p => Deno.stat(p).then(() => true, () => false);

async function runGuard(root, py, verb, file) {
  const guard = root + '/tests/checkoutguard.py';
  if (!(await exists(guard))) return {absent: true};
  const out = await new Deno.Command(py, {args: [guard, verb, file], cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: out.code, text: (td.decode(out.stdout) + td.decode(out.stderr)).trim()};
}

export async function startServer({harness, args = [], build = null, ready = '/', ms = 60000, env = {},
                                   guard = true, keep = false, root = ROOT, python = null} = {}) {
  const py = python || Deno.env.get('PARSEH_PYTHON') || 'python3';
  const base = Deno.env.get('TMPDIR') || '/tmp';
  const tree = await Deno.makeTempDir({dir: base, prefix: 'parseh-suite-'});
  const work = await Deno.makeTempDir({dir: base, prefix: 'parseh-launch-'});
  const portfile = work + '/port';
  const said = [];
  let guarded = false;
  if (guard) {
    const g = await runGuard(root, py, 'save', work + '/checkout.before');
    if (g.absent) said.push('tests/checkoutguard.py is not in this checkout: the checkout was not compared');
    else if (g.code !== 0) throw new Error('FAIL: the checkout guard could not save: ' + g.text);
    else guarded = true;
  }
  const fill = a => a.replace('{tree}', tree);
  const envAll = {...env, PARSEH_TEST_TREE: tree};
  const harnessPath = harness.startsWith('/') ? harness : root + '/' + harness;
  const drop = async () => {
    await Deno.remove(work, {recursive: true}).catch(() => {});
    if (!(keep || Deno.env.get('PARSEH_KEEP'))) await Deno.remove(tree, {recursive: true}).catch(() => {});
  };
  if (typeof build === 'function') {
    try { await build(tree); } catch (e) { await drop(); throw new Error('FAIL: the build failed: ' + (e && e.message || e)); }
  } else if (build) {
    const b = await new Deno.Command(py, {args: [harnessPath, ...build.map(fill)], cwd: root, env: envAll,
                                          stdout: 'piped', stderr: 'piped'}).output();
    if (!b.success) {
      await drop();
      throw new Error(`FAIL: ${harness} ${build.join(' ')} failed:\n` + td.decode(b.stdout) + td.decode(b.stderr));
    }
  }
  const proc = new Deno.Command(py, {args: [ROOT + '/tests/lib/bindfree.py', portfile, harnessPath, ...args.map(fill)],
                                     cwd: root, env: envAll, stdout: 'piped', stderr: 'piped'}).spawn();
  const log = [];
  const pump = async s => { for await (const c of s.pipeThrough(new TextDecoderStream())) log.push(c); };
  const pumps = [pump(proc.stdout), pump(proc.stderr)];
  let exited = null;
  proc.status.then(s => { exited = s; });
  const tail = () => log.join('').slice(-3000);

  let stopped = false;
  const srv = {tree, log: () => log.join(''), proc};
  srv.stop = async () => {
    if (stopped) return {checkout: guarded ? 'same' : 'unguarded', said};
    stopped = true;
    if (!exited) {
      try { proc.kill('SIGTERM'); } catch (_) { /* gone */ }
      const t = setTimeout(() => { try { proc.kill('SIGKILL'); } catch (_) { /* gone */ } }, 5000);
      await proc.status;
      clearTimeout(t);
    }
    await Promise.allSettled(pumps);
    let checkout = 'unguarded';
    if (guarded) {
      const g = await runGuard(root, py, 'check', work + '/checkout.before');
      if (g.code !== 0) {
        await Deno.remove(work, {recursive: true}).catch(() => {});
        if (!(keep || Deno.env.get('PARSEH_KEEP'))) await Deno.remove(tree, {recursive: true}).catch(() => {});
        throw new Error('FAIL: the checkout changed while the server ran:\n' + g.text);
      }
      checkout = 'same';
    }
    if (!(keep || Deno.env.get('PARSEH_KEEP'))) await Deno.remove(tree, {recursive: true}).catch(() => {});
    await Deno.remove(work, {recursive: true}).catch(() => {});
    return {checkout, said};
  };

  try {
    const end = Date.now() + ms;
    while (!(await exists(portfile))) {
      if (exited) throw new Error(`FAIL: ${harness} ended (code ${exited.code}) before it bound a port:\n` + tail());
      if (Date.now() >= end) throw new Error(`FAIL: ${harness} never bound a port in ${ms} ms:\n` + tail());
      await sleep(50);
    }
    srv.port = Number(await Deno.readTextFile(portfile));
    srv.base = `http://127.0.0.1:${srv.port}`;
    await until(async () => {
      if (exited) throw new Error('ended');
      const r = await fetch(srv.base + ready);
      await r.body?.cancel();
      return true;
    }, `${harness} to answer ${ready} on ${srv.port}`, {ms: Math.max(2000, end - Date.now()), every: 100,
                                                         show: async () => 'its log: ' + tail()});
  } catch (e) {
    await srv.stop().catch(() => {});
    if (/^FAIL: /.test(e.message)) throw e;
    throw new Error(`FAIL: ${harness} did not start: ${e.message}\n` + tail());
  }
  return srv;
}
