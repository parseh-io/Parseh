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

   A READY HARNESS (ready: 'READY'; tests/studio_harness.py, languages_harness.py and ten others) binds port 0 itself
   and prints `READY {json}` on stdout: srv.info is that json, srv.port its port.  Those that read commands on stdin
   answer each with one line: srv.send(cmd) writes it as JSON and returns the json of "OK {json}" (null for "OK");
   any other answer is a red naming it.  Such a harness makes its own temporary tree; the launcher's stays empty.

   THE PORT is bound by the server itself: the harness runs under tests/lib/bindfree.py, which gives it 1 for
   "{port}" and turns the bind of port 1 into a bind of port 0, then writes the port the system chose.  No port is
   chosen before it is bound (the suites' freePort() closed a port and hoped), two runs can never take the same one,
   and 7654 / 7655 are refused.

   THE TREE is a new folder under TMPDIR, given as "{tree}" and as PARSEH_TEST_TREE; it is removed at stop() unless
   keep (or PARSEH_KEEP) is set.
   PARSEH_LEXICON_DIR is a lexicon/ folder in it (the personal lexicon store, docs/glossing.md), unless env names one.

   THE CHECKOUT is compared, whole, before the server starts and after it stops, by tests-py's tests/checkoutguard.py
   (`save <file>` / `check <file>`: every file git ignores or does not track, and the tracked ones, by their bytes).
   A change is a red that names each path.  Where the guard is not in the checkout, stop() answers 'unguarded' and
   says so: never a silent pass. */
import { until } from './check.mjs';

const ROOT = await Deno.realPath(new URL('../..', import.meta.url));
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const exists = p => Deno.stat(p).then(() => true, () => false);

// Every server still running when the suite ends -- by Deno.exit, by an uncaught throw or rejection, by the end of
// the script -- is killed
// and its folders removed: a suite that forgets stop() leaves no process and no tree behind.  (Synchronous: an unload
// handler cannot wait.  The checkout is compared only by stop().)
const live = new Set();
function reap() {
  for (const s of live) {
    try { s.proc.kill('SIGKILL'); } catch (_) { /* gone */ }
    for (const d of s.folders()) try { Deno.removeSync(d, {recursive: true}); } catch (_) { /* gone */ }
  }
  live.clear();
}
// the error is not swallowed: the suite still ends red with it
for (const ev of ['unload', 'error', 'unhandledrejection']) globalThis.addEventListener(ev, reap);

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
  const notes = [];
  let guarded = false;
  if (guard) {
    const g = await runGuard(root, py, 'save', work + '/checkout.before');
    if (g.absent) notes.push('tests/checkoutguard.py is not in this checkout: the checkout was not compared');
    else if (g.code !== 0) throw new Error('FAIL: the checkout guard could not save: ' + g.text);
    else guarded = true;
  }
  const fill = a => a.replace('{tree}', tree);
  // the personal lexicon store (lexicon/, docs/glossing.md) in the tree, never the checkout's; a suite may name its own
  const envAll = {PARSEH_LEXICON_DIR: tree + '/lexicon', ...env, PARSEH_TEST_TREE: tree};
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
  const lines = ready === 'READY';
  const proc = new Deno.Command(py, {args: [ROOT + '/tests/lib/bindfree.py', portfile, harnessPath, ...args.map(fill)],
                                     cwd: root, env: envAll, stdin: lines ? 'piped' : 'null',
                                     stdout: 'piped', stderr: 'piped'}).spawn();
  const log = [];
  // READY harnesses speak in lines on stdout: "READY {json}" once, then one answer ("OK", "OK {json}", other = refused)
  // per command written on stdin.  Every line is kept in the log as well.
  const said = [], waiting = [];
  let buf = '';
  const line = l => { if (waiting.length) waiting.shift()(l); else said.push(l); };
  const nextLine = () => new Promise(res => said.length ? res(said.shift()) : waiting.push(res));
  const pump = async (s, split) => {
    for await (const c of s.pipeThrough(new TextDecoderStream())) {
      log.push(c);
      if (!split) continue;
      buf += c;
      let at;
      while ((at = buf.indexOf('\n')) >= 0) { line(buf.slice(0, at)); buf = buf.slice(at + 1); }
    }
  };
  const pumps = [pump(proc.stdout, lines), pump(proc.stderr, false)];
  let exited = null;
  proc.status.then(s => { exited = s; });
  const tail = () => log.join('').slice(-3000);

  let stopped = false, writer = null;
  const srv = {tree, log: () => log.join(''), proc};
  const entry = {proc, folders: () => (keep || Deno.env.get('PARSEH_KEEP')) ? [work] : [work, tree]};
  live.add(entry);
  srv.stop = async () => {
    if (stopped) return {checkout: guarded ? 'same' : 'unguarded', said: notes};
    stopped = true;
    live.delete(entry);
    if (writer) await writer.close().catch(() => {});
    else if (lines) await proc.stdin.close().catch(() => {});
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
    return {checkout, said: notes};
  };

  try {
    const end = Date.now() + ms;
    if (lines) {
      let info = null;
      while (!info) {
        let timer;
        const l = await Promise.race([nextLine(), proc.status.then(() => null),
                                      new Promise(r => { timer = setTimeout(() => r('TIMEOUT'), Math.max(0, end - Date.now())); })]);
        clearTimeout(timer);
        if (l === null) {
          await Promise.allSettled(pumps);
          if (!said.length) throw new Error(`FAIL: ${harness} ended (code ${exited && exited.code}) before it said READY:\n` + tail());
          continue;
        }
        if (l === 'TIMEOUT') throw new Error(`FAIL: ${harness} never said READY in ${ms} ms:\n` + tail());
        const m = l && /^READY (\{.*\})\s*$/.exec(l);
        if (m) info = JSON.parse(m[1]);
      }
      srv.info = info;
      srv.port = info.port;
      srv.base = `http://127.0.0.1:${srv.port}`;
      writer = proc.stdin.getWriter();
      const enc = new TextEncoder();
      srv.send = async cmd => {
        await writer.write(enc.encode(JSON.stringify(cmd) + '\n'));
        const got = await Promise.race([nextLine(), proc.status.then(() => null)]);
        if (got === null) throw new Error(`FAIL: the harness ended while asked ${JSON.stringify(cmd)}:\n` + tail());
        if (got !== 'OK' && !got.startsWith('OK ')) throw new Error(`FAIL: the harness answered ${got} to ${JSON.stringify(cmd)}`);
        return got.length > 3 ? JSON.parse(got.slice(3)) : null;
      };
      return srv;
    }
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
