// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT ONLY A SECOND PROGRAM, OR THREADS THAT RACE, CAN SAY OF THE DICTIONARIES AND THE GLOSSING: the worker of the CTranslate2
   translators (its library stood in for) loaded, let go, fallen over and stopped; the analyzers' program with nothing of its caller's
   environment, and a stopped install gone on with; what a fresh Python opens for a compile of the lexicon, and where it writes; a made-up
   language in a copied tree; the LaTeX preamble of a language in texlua; the downloads' queue ending, cancelled and begun at once.
   The modules are glosses_programs/*.py, each in a process of its own.  The rules are the function tests'.  (Parseh is not started.) */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const PARTS = {analyzer_install: 2, analyzer_seed: 4, ct2: 10, lexicon: 2, language_made_up: 2, preamble: 2, queue_ends: 5};
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";

journey('glosses: what only a second program says', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  await Promise.all(Object.entries(PARTS).map(async ([name, many]) => {
    const at = `${t.srv.tree}/${name}`; await Deno.mkdir(at);
    const r = await new Deno.Command(PY, {args: ['tests/smart/journey/glosses_programs/one.py', name, at], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
    let got = {checks: [], skipped: []};
    try { got = JSON.parse(text(r.stdout).trim().split('\n').at(-1)); } catch { /* said below */ }
    t.eq([r.code, got.checks.length + got.skipped.length], [0, many], `${name}: all of them ran` + (r.code ? '\n' + text(r.stderr).slice(-900) : ''));
    for (const c of got.checks) t.ok(c.ok, `${name}: ${c.name}`, c.seen);
    for (const s of got.skipped) console.log(`   not asked here: ${name}: ${s}`);
  }));
});
