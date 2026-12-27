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

   MORE (a0.8.7 tests rework, lane 2), each tested in tests/lib/server_test.mjs:
     program: '<python source>'   in place of harness: an inline program (the suites' `python -c` hubs), written into
                                  the launcher's work folder and run as a harness file, "{tree}" and "{port}" as ever
     port: <n>                    the server given that port, not one of the system's choosing (refused: 7654, 7655,
                                  under 1024); it must be free.  Most suites want a restart instead:
     await srv.restart({signal})  the process ended (SIGTERM, or 'SIGKILL' for a crash) and started again ON THE SAME
                                  PORT over the same tree, the guard's snapshot and the log kept: a page that keeps its
                                  origin (a service worker, a phone's pages, a port written into config/network.json
                                  after the first start) meets its computer back.  Not for a READY harness.
     await srv.down({signal})     the process ended the same way and NOT started again: the port refuses (a computer
     await srv.up()               switched off) for as long as the suite wants; up() starts it on the same port, over
                                  the same tree; up({env}) with these variables too, for that one run (the same
                                  computer back as another release).  srv.isDown() says which.  stop() ends a down one as well
     srv.pause() / srv.resume()   SIGSTOP / SIGCONT: a computer that answers nothing (silence, not refusal), and back;
                                  stop() lets a paused one go first
     stdout: 'null'               the server's stdout not piped (stderr still in the log); not for a READY harness
     build: async tree => {…}     the tree the suite writes before the start (above)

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
const OWNERS = [7654, 7655];   // the owner's Parseh and its rehearsal: never given to a test server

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

export async function startServer({harness = null, program = null, args = [], build = null, ready = '/', ms = 60000,
                                   env = {}, guard = true, keep = false, root = ROOT, python = null, port = null,
                                   stdout = 'piped'} = {}) {
  const py = python || Deno.env.get('PARSEH_PYTHON') || 'python3';
  if (!harness === !program) throw new Error('startServer: give a harness or a program, one of them');
  if (stdout !== 'piped' && stdout !== 'null') throw new Error(`startServer: stdout is 'piped' or 'null', not ${stdout}`);
  const lines = ready === 'READY';
  if (lines && stdout !== 'piped') throw new Error("startServer: a READY harness speaks on its stdout: it cannot be 'null'");
  if (port !== null && (!Number.isInteger(port) || port < 1024 || port > 65535 || OWNERS.includes(port)))
    throw new Error(`startServer: port ${port} is not a port a test server may be given`);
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
  // a program given as its source (the suites' inline `python -c` hubs) is written into the work folder and run as a
  // harness file: the same port, the same guard, the same log
  let harnessPath, name;
  if (program !== null) {
    harnessPath = work + '/program.py';
    await Deno.writeTextFile(harnessPath, program);
    name = 'the inline program';
  } else {
    harnessPath = harness.startsWith('/') ? harness : root + '/' + harness;
    name = harness;
  }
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
      throw new Error(`FAIL: ${name} ${build.join(' ')} failed:\n` + td.decode(b.stdout) + td.decode(b.stderr));
    }
  }

  const log = [];
  const tail = () => log.join('').slice(-3000);
  let stopped = false;
  const srv = {tree, log: () => log.join('')};
  const entry = {proc: null, folders: () => (keep || Deno.env.get('PARSEH_KEEP')) ? [work] : [work, tree]};
  live.add(entry);

  // ONE RUN of the server's process: spawned, its lines pumped, its port known and answering.  A restart is another
  // run on the port the first one bound (`given`): the tree, the guard's snapshot and the log are kept across runs.
  let run = null;
  async function launch(given, env2 = {}) {
    try { await Deno.remove(portfile); } catch (_) { /* first run */ }
    const r = {said: [], waiting: [], buf: '', exited: null, writer: null};
    const procEnv = given === null ? envAll : {...envAll, ...env2, PARSEH_BIND_PORT: String(given)};
    r.proc = new Deno.Command(py, {args: [ROOT + '/tests/lib/bindfree.py', portfile, harnessPath, ...args.map(fill)],
                                   cwd: root, env: procEnv, stdin: lines ? 'piped' : 'null',
                                   stdout: stdout, stderr: 'piped'}).spawn();
    entry.proc = srv.proc = r.proc;
    // READY harnesses speak in lines on stdout: "READY {json}" once, then one answer ("OK", "OK {json}", other =
    // refused) per command written on stdin.  Every line is kept in the log as well.
    const line = l => { if (r.waiting.length) r.waiting.shift()(l); else r.said.push(l); };
    r.nextLine = () => new Promise(res => r.said.length ? res(r.said.shift()) : r.waiting.push(res));
    const pump = async (st, split) => {
      for await (const c of st.pipeThrough(new TextDecoderStream())) {
        log.push(c);
        if (!split) continue;
        r.buf += c;
        let at;
        while ((at = r.buf.indexOf('\n')) >= 0) { line(r.buf.slice(0, at)); r.buf = r.buf.slice(at + 1); }
      }
    };
    r.pumps = [pump(r.proc.stderr, false)];
    if (stdout === 'piped') r.pumps.push(pump(r.proc.stdout, lines));
    r.proc.status.then(st => { r.exited = st; });
    run = r;
    const end = Date.now() + ms;
    if (lines) {
      let info = null;
      while (!info) {
        let timer;
        const l = await Promise.race([r.nextLine(), r.proc.status.then(() => null),
                                      new Promise(res => { timer = setTimeout(() => res('TIMEOUT'), Math.max(0, end - Date.now())); })]);
        clearTimeout(timer);
        if (l === null) {
          await Promise.allSettled(r.pumps);
          if (!r.said.length) throw new Error(`FAIL: ${name} ended (code ${r.exited && r.exited.code}) before it said READY:\n` + tail());
          continue;
        }
        if (l === 'TIMEOUT') throw new Error(`FAIL: ${name} never said READY in ${ms} ms:\n` + tail());
        const m = l && /^READY (\{.*\})\s*$/.exec(l);
        if (m) info = JSON.parse(m[1]);
      }
      srv.info = info;
      srv.port = info.port;
      srv.base = `http://127.0.0.1:${srv.port}`;
      r.writer = r.proc.stdin.getWriter();
      return;
    }
    while (!(await exists(portfile))) {
      if (r.exited) throw new Error(`FAIL: ${name} ended (code ${r.exited.code}) before it bound ${given === null ? 'a port' : 'port ' + given}:\n` + tail());
      if (Date.now() >= end) throw new Error(`FAIL: ${name} never bound ${given === null ? 'a port' : 'port ' + given} in ${ms} ms:\n` + tail());
      await sleep(50);
    }
    srv.port = Number(await Deno.readTextFile(portfile));
    srv.base = `http://127.0.0.1:${srv.port}`;
    await until(async () => {
      if (r.exited) throw new Error('ended');
      const res = await fetch(srv.base + ready);
      await res.body?.cancel();
      return true;
    }, `${name} to answer ${ready} on ${srv.port}`, {ms: Math.max(2000, end - Date.now()), every: 100,
                                                    show: async () => 'its log: ' + tail()});
  }

  // the process of this run ended: by `sig`, SIGKILL after 5 s
  async function end(r, sig) {
    if (r.writer) await r.writer.close().catch(() => {});
    else if (lines) await r.proc.stdin.close().catch(() => {});
    if (!r.exited) {
      // a paused one is let go first for a signal it must handle; SIGKILL ends it where it stands (not a byte more)
      if (sig !== 'SIGKILL') try { r.proc.kill('SIGCONT'); } catch (_) { /* gone */ }
      try { r.proc.kill(sig); } catch (_) { /* gone */ }
      const t = setTimeout(() => { try { r.proc.kill('SIGKILL'); } catch (_) { /* gone */ } }, 5000);
      await r.proc.status;
      clearTimeout(t);
    }
    await Promise.allSettled(r.pumps);
  }

  srv.send = async cmd => {
    if (!lines) throw new Error('send: only a READY harness reads commands');
    const r = run;
    await r.writer.write(new TextEncoder().encode(JSON.stringify(cmd) + '\n'));
    const got = await Promise.race([r.nextLine(), r.proc.status.then(() => null)]);
    if (got === null) throw new Error(`FAIL: the harness ended while asked ${JSON.stringify(cmd)}:\n` + tail());
    if (got !== 'OK' && !got.startsWith('OK ')) throw new Error(`FAIL: the harness answered ${got} to ${JSON.stringify(cmd)}`);
    return got.length > 3 ? JSON.parse(got.slice(3)) : null;
  };
  // SIGSTOP / SIGCONT: a computer that answers nothing (docs: silence, not refusal), and back
  srv.pause = () => { if (isDown) throw new Error('pause: the server is down'); run.proc.kill('SIGSTOP'); };
  srv.resume = () => { run.proc.kill('SIGCONT'); };
  // the server ended (SIGTERM, or `signal`: 'SIGKILL' for a crash) and started again ON THE SAME PORT, over the same
  // tree: what a page that keeps its origin (a service worker, a phone's pages) meets when its computer restarts.
  // The port is free between the two runs; a READY harness binds its own and cannot be given one.
  // down() and up() are the same two halves with the computer off in between, for as long as the suite wants: the
  // process gone and the port refusing (switched off, not unreachable: that is pause()), the tree kept.
  let isDown = false;
  const refuse = who => {
    if (stopped) throw new Error(`${who}: the server was stopped`);
    if (lines) throw new Error(`${who}: a READY harness binds its own port; it cannot be started on the same one`);
  };
  const again = async (was, note, env2) => {
    log.push(note);
    try { await launch(was, env2); }
    catch (e) { await srv.stop().catch(() => {}); throw e; }
    if (srv.port !== was) throw new Error(`FAIL: started again on ${srv.port}, not on ${was}`);
  };
  srv.restart = async ({signal = 'SIGTERM'} = {}) => {
    refuse('restart');
    if (isDown) throw new Error('restart: the server is down; up() starts it again');
    const was = srv.port;
    await end(run, signal);
    await again(was, `\n-- restarted on ${was} after ${signal} --\n`);
  };
  srv.down = async ({signal = 'SIGTERM'} = {}) => {
    refuse('down');
    if (isDown) throw new Error('down: the server is down already');
    await end(run, signal);
    isDown = true;
    log.push(`\n-- down on ${srv.port} after ${signal} --\n`);
  };
  srv.up = async ({env: env2 = {}} = {}) => {
    refuse('up');
    if (!isDown) throw new Error('up: the server is not down');
    isDown = false;
    await again(srv.port, `\n-- up again on ${srv.port} --\n`, env2);
  };
  srv.isDown = () => isDown;
  srv.stop = async () => {
    if (stopped) return {checkout: guarded ? 'same' : 'unguarded', said: notes};
    stopped = true;
    live.delete(entry);
    if (run) await end(run, 'SIGTERM');
    let checkout = 'unguarded';
    if (guarded) {
      const g = await runGuard(root, py, 'check', work + '/checkout.before');
      if (g.code !== 0) {
        await drop();
        throw new Error('FAIL: the checkout changed while the server ran:\n' + g.text);
      }
      checkout = 'same';
    }
    await drop();
    return {checkout, said: notes};
  };

  try {
    await launch(port);
    if (port !== null && srv.port !== port) throw new Error(`FAIL: ${name} bound ${srv.port}, not the port ${port} it was given`);
  } catch (e) {
    await srv.stop().catch(() => {});
    if (/^FAIL: /.test(e.message)) throw e;
    throw new Error(`FAIL: ${name} did not start: ${e.message}\n` + tail());
  }
  return srv;
}
