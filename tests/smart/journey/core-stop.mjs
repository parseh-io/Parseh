// SPDX-License-Identifier: GPL-3.0-or-later
/* NOTHING PARSEH STARTED OUTLIVES IT, OR ITS CANCEL: only real processes, looked up by their ids, show that they are gone
   (lib/stopping.py, lib/ownprograms.py, lib/latexdraw.py, lib/audiofile.py, serve.py's stop).  What stays of the files, and who may
   end what, is fn/core-stopping.py's. */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, '');
const BOOK = 'books/italian/storia', DOC = 'library/english/a-doc';
// every stand-in sleeps its own number of seconds, so that it is known by its command line; the one of ffmpeg gives a long recording's sound slowly, for Parseh looks between two pieces of it
const CHROME = "#!/bin/sh\nsh -c 'sleep 611 & sleep 612' &\n(sleep 613 &)\nsleep 614\n";      // Chrome's shape: a child's child, and a helper that lets go of its parent
const TEX = `#!/bin/sh
[ "$1" = --version ] && { echo "TeX 3.14"; exit 0; }
case "$*" in *exlex-probe*) echo EXLEX-IT-OK > probe.log; exit 0;; esac
echo "$0" >> "$STOP_TREE/begun"
for a in "$@"; do last="$a"; done
base="$(basename "$last" .tex)"
for e in pdf aux log; do printf half > "$base.$e"; done
case "$0" in */lualatex) sleep 631;; */xelatex) sleep 632;; *) sleep 633;; esac &
wait
`;
const PROGRAM = String.raw`
import contextlib, fcntl, json, os, pty, runpy, select, signal, subprocess, sys, termios, threading, time
TREE, PORT = sys.argv[1:3]
LIB = os.path.abspath("lib")               # (the harness changes folder)
sys.path[:0] = [os.path.abspath("tests"), LIB]
at = lambda n: os.path.join(TREE, n)
here = lambda n: os.path.exists(at(n))
def wait_for(n):
    while not here(n):
        time.sleep(.05)
    return open(at(n)).read()

# a terminal of its own, whose window can be closed
os.setsid()
window, tty = pty.openpty()
fcntl.ioctl(tty, termios.TIOCSCTTY, 0)
out = os.dup(1)
for fd in (0, 1, 2):
    os.dup2(tty, fd)
os.close(tty)
def shown():
    while not here("close-the-window"):
        if select.select([window], [], [], .05)[0]:
            with contextlib.suppress(OSError):
                os.write(out, os.read(window, 65536))
    os.close(window)
threading.Thread(target=shown, daemon=True).start()

short = os.open(at("tmp"), os.O_RDONLY)             # Chrome's socket has no room for a long path
os.environ.update(STOP_TREE=TREE, PATH=at("bin") + os.pathsep + os.environ["PATH"], TMPDIR="/proc/%d/fd/%d" % (os.getpid(), short), PARSEH_NO_RECORDER="0",
                  PARSEH_CHROME=os.environ.get("STOP_CHROME") or at("bin/chrome"), SYNC_JOBS_FAKE=json.dumps({"build_in": at("checkout")}))

def on_a_thread(fn, *a, **kw):
    t = threading.Thread(target=fn, args=a, kwargs=kw, daemon=True)
    t.start()
    return t

def programs():
    """What a job's thread, or a page's, starts and waits for an hour."""
    more = wait_for("go")
    import jobsrecord, ownprograms, syncjobs
    on_a_thread(jobsrecord.headless, "a" * 24, syncjobs.LOCAL_BASE + "/__jobs/record/" + "a" * 24 + "?auto=1", lambda: "")
    on_a_thread(subprocess.run, ["sleep", "621"], capture_output=True)
    on_a_thread(subprocess.run, ["sh", "-c", "sleep 622; true"])
    subprocess.Popen(["sleep", "623"])              # nobody holds it
    if "more" in more:
        subprocess.Popen(["sh", "-c", "trap '' TERM; sleep 624; true"])
        ownprograms.leave(subprocess.Popen(["sleep", "641"], start_new_session=True))

def jobs():
    """Three jobs another computer sent, whose programs are ended in three ways."""
    wait_for("jobs")
    import audiofile, latexdraw, latexthemes, syncjobs as J
    latexdraw.compiler = lambda name, fresh=False: {"path": at("bin/atex"), "version": "TeX 3.14", "miktex": False}
    audiofile.ffmpeg = lambda: at("bin/a-ffmpeg")
    look = latexthemes.resolve(None)
    blocks = [{"tex": x, "theme": None, "ck": latexdraw.content_key(x, look), "compiler": look["compiler"]} for x in ("\\draw (0,0) -- (1,1);", "\\draw (0,0) -- (1,2);")]
    sent, threads = {}, []
    for kind, args in (("book-build", {"what": "pdf"}), ("latex-draw", {"blocks": blocks}), ("estimate", {"kind": "point", "start": 0.0, "end": 7200.0, "texts": ["a"], "inner": "rec.m4a"})):
        jid = kind.replace("-", "")[:4] * 3
        sent[kind] = J._doc()["doing"][jid] = {"id": jid, "kind": kind, "unit": "book:italian/storia", "args": args, "asked_by": "asker", "asked_by_name": "Asker", "state": "taken", "say": "", "at": time.time(), "result": None, "outputs": {}, "inputs": {}}
        J.RUNNERS[kind] = J.KINDS[kind]["run"]
        threads.append(on_a_thread(J._work, jid))
    wait_for("cancel")
    for rec in list(sent.values()):
        J.op_drop("asker", {"id": rec["id"], "cancelled": True}, None)
    for t in threads:
        t.join()
    said = {"jobs": {k: r["state"] for k, r in sent.items()}, "cannot be drawn": latexdraw._FAILED, "run": as_subprocess()}
    open(at("said.part"), "w").write(json.dumps(said))
    os.replace(at("said.part"), at("said"))

def as_subprocess():
    """stopping.run beside subprocess.run, with real programs."""
    import stopping as S
    cmd = [sys.executable, "-c", "import os,sys; print(os.getpgid(0)); sys.stderr.write('e'); sys.exit(3)"]
    seen = lambda r: [r.returncode, int(r.stdout) == os.getpgid(0), r.stderr]
    got = {"plain": seen(S.run(cmd, capture_output=True, text=True))}
    for name, stopped in (("no job", None), ("a job", lambda: False)):
        errors = []
        with S.job(stopped):
            for c, kw in ((["/no/such/program"], {}), (["sleep", "60"], {"timeout": .3}), (cmd, {"check": True, "capture_output": True})):
                try:
                    S.run(c, **kw)
                except Exception as e:
                    errors.append(type(e).__name__)
            got[name] = [seen(S.run(cmd, capture_output=True, text=True)), errors, S.run(["cat"], input=b"x", capture_output=True).stdout.decode()]
    asked = []
    with S.job(lambda: bool(asked)):
        with S.started(["true"]) as p:
            p.wait()
            asked.append(1)
        got["ended by itself"] = "no error"
        try:
            S.run(["true"])
        except S.Stopped:
            got["the next one"] = "not begun"
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r)\nimport atexit, os, signal, stopping\natexit.register(print, 'its own way out')\nos.kill(os.getpid(), signal.SIGHUP)\nprint('went on')" % LIB], capture_output=True, text=True, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_DFL))
    got["a helper's window closed"] = [r.stdout, r.returncode]
    r = subprocess.run([sys.executable, "-c", "import subprocess, sys, threading\nsys.path.insert(0, %r)\nimport ownprograms\nownprograms.watch()\nownprograms.end_all()\ndef late():\n    try:\n        subprocess.run(['true'])\n        print('started')\n    except OSError:\n        print('refused')\nt = threading.Thread(target=late)\nt.start()\nt.join()" % LIB], capture_output=True, text=True)
    got["one begun late"] = r.stdout.strip()
    return got

on_a_thread(programs)
on_a_thread(jobs)
sys.argv = ["sync_harness.py", "serve", TREE, PORT]
runpy.run_path(os.path.abspath("tests/sync_harness.py"), run_name="__main__")
`;

const files = {[`checkout/${BOOK}/book.json`]: '{"title": "Storia", "language": "italian", "main": "main.tex"}', [`checkout/${BOOK}/main.tex`]: '\\input{ch1}\n', [`checkout/${BOOK}/ch1.tex`]: 'Una storia.\n',
  [`checkout/${BOOK}/main.pdf`]: 'the last whole PDF', [`checkout/${BOOK}/.build-key`]: 'an older key', [`checkout/${BOOK}/reader/index.html`]: 'the last whole reader', [`checkout/${BOOK}/rec.m4a`]: 'sound',
  [`${DOC}/source.md`]: '---\ntitle: A doc\ntarget: en\n---\n\nText.\n', [`${DOC}/meta.json`]: '{"id": "a-doc", "title": "A doc"}', [`${DOC}/build/main.pdf`]: 'the last whole PDF', [`${DOC}/build/images/a.png`]: 'its picture', 'tmp/.keep': ''};
const WHOLE = [`checkout/${BOOK}/main.pdf`, `checkout/${BOOK}/reader/index.html`, `${DOC}/build/main.pdf`, `${DOC}/build/images/a.png`];
const programs = {chrome: CHROME, lualatex: TEX, xelatex: TEX, atex: TEX, 'a-ffmpeg': '#!/usr/bin/env python3\nimport sys, time\nwhile 1:\n    sys.stdout.buffer.write(bytes(4000)); sys.stdout.flush(); time.sleep(.01)\n'};

async function build(tree) {
  for (const [n, text] of Object.entries(files)) {
    await Deno.mkdir(`${tree}/${n}`.replace(/\/[^/]*$/, ''), {recursive: true});
    await Deno.writeTextFile(`${tree}/${n}`, text);
  }
  await Deno.mkdir(tree + '/bin'); await Deno.mkdir(tree + '/root');
  for (const [n, text] of Object.entries(programs)) { await Deno.writeTextFile(`${tree}/bin/${n}`, text); await Deno.chmod(`${tree}/bin/${n}`, 0o755); }
  await Deno.copyFile(ROOT + '/build.sh', tree + '/checkout/build.sh');
  await Deno.symlink(ROOT + '/lib', tree + '/checkout/lib');
  await Deno.symlink(tree + '/checkout/books', tree + '/root/books');
}

/* every process: {id: [its parent, its group, when it started]} */
function table() {
  const out = new Map();
  for (const {name} of Deno.readDirSync('/proc')) if (/^\d+$/.test(name)) try {
    const f = Deno.readTextFileSync(`/proc/${name}/stat`).replace(/^.*\) /s, '').split(' ');
    if (!'ZX'.includes(f[0])) out.set(+name, [+f[1], +f[2], f[19]]);
  } catch { /* gone meanwhile */ }
  return out;
}
/* what runs under this one: its children, theirs, and their groups' */
function under(pid) {
  const all = table(), fam = new Set([pid]);
  for (let n = 0; n !== fam.size;) {
    n = fam.size;
    const groups = new Set([...fam].map(p => all.get(p)?.[1]));
    for (const [p, [parent, group]] of all) if (fam.has(parent) || groups.has(group)) fam.add(p);
  }
  fam.delete(pid);
  return [...fam].map(p => ({p, born: all.get(p)[2], line: lineOf(p)}));
}
const lineOf = p => { try { return Deno.readTextFileSync(`/proc/${p}/cmdline`).replaceAll('\0', ' ').trim(); } catch { return ''; } };
const still = seen => { const all = table(); return seen.filter(x => all.get(x.p)?.[2] === x.born); };

journey('core: what Parseh started ends with its cancel, and with Parseh, however it is stopped', {install: {program: PROGRAM, args: ['{tree}', '{port}'], build, ready: '/__version'}}, async t => {
  const {srv} = t, tree = srv.tree, seconds = ns => ns.map(n => 'sleep ' + n);
  const put = (n, text = '') => Deno.writeTextFile(`${tree}/${n}`, text);
  const runs = async (what, ns, named = '') => { let now; await t.until(what, () => { now = under(srv.proc.pid); return seconds(ns).every(s => now.some(x => x.line === s)) && now.some(x => x.line.includes(named)); }); return now; };
  const whole = () => WHOLE.map(n => Deno.readTextFileSync(`${tree}/${n}`));
  const begun = () => { try { return Deno.readTextFileSync(tree + '/begun').split('\n').length - 1; } catch { return 0; } };
  const press = (path, body) => fetch(t.base + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(r => r.body?.cancel(), () => {});   // Parseh is stopped while it answers

  await put('jobs');
  const sent = await runs('the programs of three jobs another computer sent', [631, 633], '/bin/a-ffmpeg ');
  await put('cancel');
  await t.until('the three jobs over', () => { try { return Deno.statSync(tree + '/said').isFile; } catch { return false; } });
  const said = JSON.parse(await Deno.readTextFile(tree + '/said'));
  for (const n of ['jobs', 'cancel']) await Deno.remove(`${tree}/${n}`);        // asked once, not at every start
  t.eq([said.jobs, still(sent).map(x => x.line)], [{'book-build': 'cancelled', 'latex-draw': 'cancelled', estimate: 'cancelled'}, []], 'cancelled: a build, the drawings and the sound of an estimate are over, and no program of theirs runs');
  t.eq([said['cannot be drawn'], begun()], [{}, 2], 'the drawing stopped is not one that cannot be drawn, and the second was not begun');
  const plain = [3, true, 'e'], errors = ['FileNotFoundError', 'TimeoutExpired', 'CalledProcessError'];
  t.eq(said.run, {plain, 'no job': [plain, errors, 'x'], 'a job': [[3, false, 'e'], errors, 'x'], 'ended by itself': 'no error', 'the next one': 'not begun', "a helper's window closed": ['its own way out\n', 129], 'one begun late': 'refused'},
    'a program answers and fails as it always did; in a job it has a group of its own; one that ended by itself was not stopped; none is started once Parseh is stopping');

  const ways = {'the page’s Stop': () => press('/__shutdown', {}), 'the studio’s Stop': () => press('/studio/api/shutdown', {}), 'SIGTERM': () => srv.proc.kill('SIGTERM'), 'Ctrl-C': () => srv.proc.kill('SIGINT'), 'the window closed': () => put('close-the-window')};
  for (const [way, stop] of [...Object.entries(ways), ['a real Chrome', () => srv.proc.kill('SIGTERM')]]) {
    const first = way === 'the page’s Stop', chrome = way === 'a real Chrome';
    if (!first) await srv.up(chrome ? {env: {STOP_CHROME: Deno.env.get('CHROME_BIN')}} : {});
    await put('go', first ? 'more' : '');
    if (!chrome) for (const [path, body] of [[`/${BOOK}/__build`, {what: 'pdf', send_to: 'here'}], ['/studio/api/docs/a-doc/build', {send_to: 'here'}]]) press(path, body);
    let seen = await runs(way + ': the programs', [621, 622, 623, ...(chrome ? [] : [611, 612, 613, 614, 631, 632]), ...(first ? [624, 641] : [])]);
    if (chrome) await t.until('Chrome shows a page', () => (seen = under(srv.proc.pid)).some(x => x.line.includes('--type=renderer')));
    const made = begun(), mine = seen.find(x => x.line === 'sleep 641');
    let over = false;
    srv.proc.status.then(() => { over = true; });
    await stop();
    await t.until(way + ': Parseh ended', () => over);
    const left = still(seen);
    if (mine) { t.ok(left.some(x => x.p === mine.p), 'a program meant to outlive Parseh does'); Deno.kill(mine.p, 'SIGKILL'); }
    for (const x of left) if (x !== mine && still([x]).length) try { Deno.kill(x.p, 'SIGKILL'); } catch { /* gone */ }
    t.eq([left.filter(x => x.p !== mine?.p).map(x => x.line), begun() - made, [...Deno.readDirSync(tree + '/tmp')].map(x => x.name).filter(n => n.startsWith('parseh-rec-'))], [[], 0, []], `${way}: no program is left, none was begun on the way out, and the recording’s folder is gone`);
    if (!chrome) t.eq(whole(), ['the last whole PDF', 'the last whole reader', 'the last whole PDF', 'its picture'], `${way}: the last whole PDFs are back`);
    for (const n of ['go', 'close-the-window']) await Deno.remove(`${tree}/${n}`).catch(() => {});
    await srv.down();
  }
});
