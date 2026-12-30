// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PROGRAMS AROUND PARSEH, RUN: the shell scripts by a shell, the Windows launcher's copy of what a server prints, and the update's helper
   killed half way.  Only a real program shows what a shell makes of a script, what a pipe makes of a letter, and what is on the disk after a
   kill.  The rules: fn/install-runtime.py, fn/install-launcher.py, fn/core-faultlog.py, fn/install-update.py.  (Parseh is not started.) */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
async function run(cmd, {cwd = ROOT, env = {}, clear = false} = {}) {
  const r = await new Deno.Command(cmd[0], {args: cmd.slice(1), cwd, env, clearEnv: clear}).output(), text = b => new TextDecoder().decode(b);
  return {code: r.code, out: text(r.stdout), err: text(r.stderr)};
}
const put = async (path, text, mode) => { await Deno.mkdir(path.replace(/\/[^/]*$/, ''), {recursive: true}); await Deno.writeTextFile(path, text); if (mode) await Deno.chmod(path, mode); };

const LAUNCHER = String.raw`
import io, json, os, sys
sys.path[:0] = [os.path.abspath("lib")]
import launcher
os.chdir(sys.argv[1])
def shown(code, rotate=True, **env):
    console = io.BytesIO()
    p, copier = launcher.serve_logged([sys.executable, "-u", "-c", code], rotate=rotate, log="serve.log", console=console, env=dict(os.environ, **env))
    rc = p.wait(30); copier.join(30)
    log = open("serve.log", "rb").read()
    return [rc, log.decode("utf-8"), console.getvalue() == log]
got = {"persian": shown("print('\u06a9\u062a\u0627\u0628'); print('after')", PYTHONIOENCODING="ascii"), "no letter": shown("print('bad name: x' + chr(0xdcff)); print('after')"),
       "falls": shown("import os; print('log is', os.environ['PARSEH_LOG'], os.environ['PARSEH_LAUNCHER'], flush=True); raise RuntimeError('boom')")}
got["before"] = open("serve.log.1", encoding="utf-8").read()
got["updated"] = shown("print('after the update')", rotate=False)
kept = {}
launcher.os.name, launcher.subprocess.Popen = "nt", lambda cmd, **kw: kept.update(kw) or type("P", (), {"stdout": io.BytesIO(b"")})
launcher.serve_logged(["serve.py"], rotate=False, log="other.log", console=io.BytesIO())[1].join(30)
os.name = "posix"
got["group"] = [kept.get("creationflags", 0) & 0x200, "start_new_session" in kept]
print(json.dumps(got))`;
const UPDATE = String.raw`
import json, os, runpy, signal, subprocess, sys, time, types
from pathlib import Path
sys.path[:0] = [os.path.abspath(x) for x in ("tests/smart", "lib")]
f = runpy.run_path("tests/smart/fn/install-update.py")
got = {}
for what in ("carried on", "undone"):
    p = f["Parseh"](types.SimpleNamespace(tmp=Path(sys.argv[1])), at=what)
    p.chosen()
    p.job = p.u.begin(p.root)
    h = subprocess.Popen([sys.executable, str(p.at(p.u.WORK, "helper.py")), "run", p.root], cwd=p.root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, PARSEH_UPDATE_TEST_DELAY="0.4"))
    while not (p.u.state(p.root).get("phase") == "replace" and (p.u.state(p.root).get("done") or 0) >= 3):
        assert h.poll() is None, "the helper ended"
        time.sleep(.02)
    h.send_signal(signal.SIGKILL); h.wait()
    half = [bool(p.u.running(p.root)), bool(p.not_as(f["A"])), bool(p.not_as(f["B"]))]
    if what == "undone":
        p.copy("release.zip").unlink()
    done = p.u.finish_first(p.root)
    r = p.report
    got[what] = {"half": half, "asked": done, "left": p.not_as(f["B"] if what == "carried on" else f["A"]), "running": bool(p.u.running(p.root)), "new": p.at("lib/new.py").exists(),
                 "mine": [k for k, x in f["MINE"].items() if p.at(k).read_bytes() != x], "report": [r.get("ok"), bool(r.get("resumed")), bool(r.get("rolled_back"))], "phase": p.u.state(p.root)["phase"]}
print("\n" + json.dumps(got))`;

const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";
journey('install: the programs around Parseh', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  const w = t.srv.tree;
  for (const f of ['install.sh', 'serve.sh', 'build.sh', 'lib/env.sh', 'Parseh.command']) t.eq(await run(['sh', '-n', f]), {code: 0, out: '', err: ''}, 'a shell reads ' + f);

  // where the environment is looked for
  const home = w + '/home', here = w + '/checkout', python = async at => { await put(at + '/bin/python3', '#!/bin/sh\n', 0o755); return at + '/bin/python3'; };
  await Deno.mkdir(home); await Deno.mkdir(here);
  const ask = async (more = {}) => (await run(['sh', '-c', `. "${ROOT}/lib/env.sh"; parseh_env; printf '%s|%s|%s' "$PARSEH_PY" "$PARSEH_PREFIX" "$PATH"`], {clear: true, env: {HOME: home, PATH: '/usr/bin:/bin', PARSEH_ROOT: here, ...more}})).out.split('|');
  t.eq((await ask())[1], '', 'no environment anywhere: none');
  const conda = await python(home + '/miniforge3/envs/' + (await run([PY, '-c', 'import sys; sys.path.insert(0, "lib"); import runtime; print(runtime.ENVNAME, end="")'])).out);
  const [py, prefix, path] = await ask();
  t.eq([py, path.startsWith(prefix + '/bin:')], [conda, true], "conda's, its programs first");
  const own = await python(here + '/.runtime/env');
  t.eq([(await ask())[0], (await ask({PARSEH_PYTHON: conda}))[0]], [own, conda], "Parseh's own before it, and the one a person names before both");

  // ./install.sh --guide, over a compile that says how it ended
  for (const f of ['install.sh', 'lib/env.sh']) await put(w + '/copy/' + f, await Deno.readTextFile(ROOT + '/' + f));
  await put(w + '/copy/html-guide/build.py', 'import os, sys\nprint("compiled")\nsys.exit(int(os.environ["GUIDE_EXIT"]))\n');
  for (const code of [0, 3]) {
    const r = await run(['sh', w + '/copy/install.sh', '--guide'], {cwd: w + '/copy', env: {PARSEH_PYTHON: PY, GUIDE_EXIT: String(code)}});
    t.eq([r.code, r.out.includes('compiled'), /== (installing|required to serve)/.test(r.out)], [code, true, false], `the guide alone is compiled, and it ends as the compile did: ${code}`);
  }

  // what a start of serve.sh does to the log
  await put(w + '/run.log', 'the run before\n');
  t.eq([(await run([PY, 'lib/faultlog.py', 'rotate', w + '/run.log'])).code, await Deno.readTextFile(w + '/run.log.1')], [0, 'the run before\n'], 'the log of the run before is kept');

  // the launcher's copy
  const l = await run([PY, '-c', LAUNCHER, w]);
  t.eq([l.code, l.err], [0, ''], 'the launcher copied what four servers printed');
  const c = JSON.parse(l.out);
  t.eq(c.persian, [0, '\u06a9\u062a\u0627\u0628\nafter\n', true], 'a Persian line is in the log and in the window, whatever the system writes in');
  t.eq(c['no letter'], [0, 'bad name: x\\udcff\nafter\n', true], 'what no letter is does not end the server');
  t.eq([c.falls[0], c.falls[1].startsWith('log is serve.log 1\n'), /RuntimeError: boom\n$/.test(c.falls[1]), c.falls[2], c.before], [1, true, true, true, c['no letter'][1]], 'a server that falls says why in both, and knows its log; the run before is kept');
  t.eq(c.updated[1], c.falls[1] + 'after the update\n', 'after an update the same log goes on');

  t.eq(c.group, [0, false], "on Windows the server stays in the window's own group, so that its Ctrl-C reaches it");

  // the update's helper, killed
  const u = await run([PY, '-c', UPDATE, w]);
  t.eq([u.code, u.err], [0, ''], 'two updates killed half way');
  const g = JSON.parse(u.out.trim().split('\n').at(-1)), end = more => ({half: [true, true, true], asked: true, left: [], running: false, new: more.new, mine: [], report: more.report, phase: more.phase});
  t.eq(g['carried on'], end({new: true, report: [true, true, false], phase: 'done'}), 'at the next start it is carried on to the new version, a person\'s things as they were');
  t.eq(g.undone, end({new: false, report: [false, true, true], phase: 'rolled-back'}), 'with its zip gone it is undone, whole');
});
