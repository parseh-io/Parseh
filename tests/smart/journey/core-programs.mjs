// SPDX-License-Identifier: GPL-3.0-or-later
/* PARSEH'S BOOKS AND DOCUMENTS THROUGH THE REAL PROGRAMS: LuaLaTeX, XeLaTeX, texlua, fc-list, openssl, a JavaScript engine, build.sh, and a real
   dictionary where this computer has one.  What a program makes of a file only the program says; the rules are fn/core-whole-….py's
   (tests/smart/whole_programs.py: the parts, each a process).  What is not on this computer is said, never red.  (Parseh is not started.) */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";

journey('core: the books and the documents through the real programs', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  const part = async name => {
    const at = `${t.srv.tree}/${name}`;
    await Deno.mkdir(at);
    const r = await new Deno.Command(PY, {args: ['tests/smart/whole_programs.py', name, at], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
    let got = null;
    try { got = JSON.parse(text(r.stdout).trim().split('\n').at(-1)); } catch { /* said below */ }
    t.ok(r.code === 0 && got, `the part ran: ${name}`, text(r.stderr).slice(-900));
    return got || {checks: [], skipped: []};
  };
  const [scripts, ...rest] = await Promise.all(['scripts', 'lua', 'languages', 'books', 'studio', 'build', 'dictionary', 'certificates'].map(part));
  for (const [name, src] of Object.entries(scripts)) {
    let said = 'read';
    try { new Function(src); } catch (e) { said = String(e); }
    t.eq(said, 'read', name + ' parses');
  }
  for (const r of rest) {
    for (const c of r.checks) t.ok(c.ok, c.name, c.seen);
    for (const s of r.skipped) console.log('   not asked here: ' + s);
  }
});
