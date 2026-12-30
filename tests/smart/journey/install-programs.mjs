// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PROGRAMS AROUND PARSEH, RUN: the shell scripts by a shell, the Windows launcher's copy of what a server prints, the update's helper
   killed half way, and the speech program's pip.  Only a real program shows what a shell makes of a script, what a pipe makes of a letter, and what is on the disk after a
   kill.  The rules: fn/install-runtime.py, fn/install-launcher.py, fn/core-faultlog.py, fn/install-update.py, fn/install-downloaders.py.  (Parseh is not started.) */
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

// a pip that says what pip says, in its order, and leaves what pip leaves: nothing is downloaded
const PIP = String.raw`
import json, os, sys, time
stage, mode, required, note = sys.argv[1:5]
open(note, "a").write("%d\n" % os.getpid())
for n in ("faster-whisper==1.2.1", "ctranslate2==4.8.2"):
    print("Collecting %s (from -r stt-requirements.txt (line 1))" % n, flush=True)
    print("  Downloading %s-1-py3-none-any.whl (0.5 kB)" % n.split("==")[0], flush=True)
    for done in (0, 250, 500):
        print("Progress %d of 500" % done, flush=True)
        if mode == "never":
            time.sleep(300)
print("Installing collected packages: faster-whisper, ctranslate2", flush=True)
if mode == "fails":
    print("ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE. If you have updated", flush=True); sys.exit(1)
dists = json.loads(required)
for d, v in dists[:1] if mode == "half" else dists:
    os.makedirs(os.path.join(stage, "%s-%s.dist-info" % (d, v or "1.0")))
print("Successfully installed faster-whisper-1.2.1 ctranslate2-4.8.2", flush=True)`;
const SPEECH = String.raw`
import json, os, sys, threading
from pathlib import Path
sys.path[:0] = [os.path.abspath("lib")]
import download, getstt as g
at, pip, note, mode = Path(sys.argv[1]) / "stt", sys.argv[2], Path(sys.argv[1]) / "pips", [""]
g.STT_DIR, g._runtime_plan, g.unavailable_reason = str(at), lambda: (1000, 3000), lambda: ""
g._run_probe = lambda timeout=30: {"ct2": "4.8.2", "cuda_devices": 0, "cuda_types": [], "cublas": {"loads": False}, "smi": None}
g.pip_command = lambda stage, *_a: [sys.executable, "-c", pip, stage, mode[0], json.dumps(list(g.REQUIRED)), str(note)]
program = lambda n: at / "runtime" / ("%d-%s" % (n, g.PYTAG))
left = lambda: sorted(p.name for p in at.iterdir() if p.name.startswith("runtime.part")) + sorted(p.name for p in (at / "tmp").iterdir())
pids = lambda: note.read_text().split() if note.exists() else []
def ends(how, **kw):
    mode[0] = how
    try:
        g.build("runtime", say=lambda m: None, **kw)
    except (download.Cancelled, SystemExit) as e:
        return [type(e).__name__, str(e), program(g.PIN["generation"]).exists(), left(), bool(g.in_use()), len(g._CHILDREN)]
    return "installed"
def alive(pid):
    try:
        os.kill(int(pid), 0); return True
    except OSError:
        return False
got = {"stopped": ends("never", cancel=lambda: bool(pids()))}
got["alive"] = [p for p in pids() if alive(p)]
got["fails"], got["half"] = ends("fails"), ends("half")
older, calls, n = program(g.PIN["generation"] - 1), [], len(pids())
for d, v in g.REQUIRED:
    (older / ("%s-%s.dist-info" % (d, v or "1.0"))).mkdir(parents=True)
mode[0], errors, was = "works", [], []
def one(**kw):
    try:
        g.build("runtime", say=lambda m: None, **kw)
    except BaseException as e:
        errors.append(repr(e))
def bar(*c):
    calls.append(c); was.append(older.exists())
two = [threading.Thread(target=one, kwargs={"progress": bar}), threading.Thread(target=one)]
for t in two: t.start()
for t in two: t.join(60)
got["works"] = {"errors": errors, "pips": len(pids()) - n, "state": g.runtime()["state"], "older": [any(was), older.exists()], "left": left()}
note.unlink(); older = Path("/nowhere"); import shutil; shutil.rmtree(at / "runtime"); calls.clear(); one(progress=bar)
got["bar"] = {"phases": [p for i, (_d, _t, p) in enumerate(calls) if not i or calls[i - 1][2] != p], "of": sorted({t for _d, t, _p in calls}), "forward": calls == sorted(calls, key=lambda c: c[0]), "ends": [calls[0][0], calls[-1][0]]}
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

  // the speech program, installed by a pip
  const s = await run([PY, '-c', SPEECH, w, PIP]);
  t.eq([s.code, s.err], [0, ''], 'the pips run');
  const h = JSON.parse(s.out.trim().split('\n').at(-1)), nothing = [false, [], false, 0];
  t.eq([h.stopped[0], h.stopped.slice(2), h.alive], ['Cancelled', nothing, []], 'Stop ends pip itself, at once, and leaves nothing');
  t.eq([/^getstt: .*not the one Parseh expects/.test(h.fails[1]), h.fails.slice(2)], [true, nothing], 'a pip that fails is said in words, and installs nothing: ' + h.fails[1]);
  t.eq([/is not there/.test(h.half[1]), h.half.slice(2)], [true, nothing], 'a program that is not whole is not kept: ' + h.half[1]);
  t.eq(h.works, {errors: [], pips: 1, state: 'ready', older: [true, false], left: []}, 'asked twice at once: one pip; the older program is there until the new one is, and then goes');
  t.eq(h.bar, {phases: ['download', 'build', 'download'], of: [1000], forward: true, ends: [0, 1000]}, 'one bar for all of it, never back, and it ends full');
});
