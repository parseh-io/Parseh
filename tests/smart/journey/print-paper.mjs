// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT ONLY THE REAL PROGRAMS CAN SAY: a PDF made by XeLaTeX or LuaLaTeX and read back, a recording heard by ffmpeg, a line of words read by
   Lua, a helper that dies with Parseh, a connection cut.  Each line below is a process of its own (tests/smart/print/), a few at a time;
   what the LaTeX says before any program reads it is functions' (fn/print-*.py, fn/studio-*.py). */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3', AT_ONCE = 6;
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";
const FILES = [['sizes', 'PrintedPdf'], ['words'], ['sizes', 'StartersInLargePrint'], ['glyphs', 'BundledFaces', 'LatinInTheTargetsText'], ['glyphs', 'GlyphFallback', 'DevanagariVerified'], ['starters'], ['followup'], ['batch'],
  ['ipa'], ['colours'], ['specials'], ['sizes', 'BlanksBesidePunctuation', 'ExerciseOnItsPages', 'VisualOrder'], ['inline'], ['connection'], ['recordings']];                    // the longest first

journey('print: on the paper, by the real programs', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  const waiting = [...FILES], text = b => new TextDecoder().decode(b);
  const one = async () => {
    for (let f; (f = waiting.shift());) {
      const at = Date.now(), r = await new Deno.Command(PY, {args: ['tests/smart/print', ...f], cwd: ROOT}).output();
      let got = {checks: [], skipped: []};
      try { got = JSON.parse(text(r.stdout).trim().split('\n').at(-1)); } catch { /* said below */ }
      t.ok(r.code === 0 && got.checks.length + got.skipped.length > 0, `it ran: ${f.join(' ')}`, text(r.stderr).slice(-900));
      for (const c of got.checks) t.ok(c.ok, `${f[0]}, ${c.name}`, c.seen);
      for (const s of got.skipped) console.log(`   not asked here: ${f[0]}: ${s}`);
      if (Deno.env.get('PRINT_TIMES')) console.log(`   ${f.join(' ')}: ${((Date.now() - at) / 1000).toFixed(1)} s`);
    }
  };
  await Promise.all(Array.from({length: AT_ONCE}, one));
  // no class of these files is forgotten above
  const said = new Set(FILES.map(f => f[0]));
  const here = [...Deno.readDirSync(ROOT + '/tests/smart/print')].map(e => e.name).filter(n => n.endsWith('.py') && n !== '__main__.py').map(n => n.slice(0, -3));
  t.eq(here.filter(n => !said.has(n)), [], 'every file of the folder is run');
  for (const n of here) {
    const named = FILES.filter(f => f[0] === n && f.length > 1).flatMap(f => f.slice(1));
    if (named.length) t.eq([...Deno.readTextFileSync(`${ROOT}/tests/smart/print/${n}.py`).matchAll(/^class (\w+)\(unittest/gm)].map(m => m[1]).filter(c => !named.includes(c)), [], `and every class of ${n}`);
  }
});
