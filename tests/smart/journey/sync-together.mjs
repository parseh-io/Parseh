// SPDX-License-Identifier: GPL-3.0-or-later
/* TWO AND THREE WHOLE PARSEHS TOGETHER, over real TLS: paired, a change carried there and back, work lent and given back, one of them asleep
   or killed on the way.  Each file of tests/smart/two/ is a process with installs of its own; a few at a time.  What the rules say is
   functions' (lib/syncrules.py, lib/syncexchange.py, lib/syncjobs.py); sync-stopped.mjs and sync-lent.mjs kill and silence one more closely. */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3', AT_ONCE = 6;
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";
const lent = (...names) => ['lent_restart', ...names.map(n => 'Again.test_' + n)];                      // the longest first
const FILES = [['jobs'], lent('a_fill_before_its_first_landing', 'a_video'), lent('a_regloss', 'a_text_s_sentences', 'a_count'), ['exchange'], ['one_record'], ['lent_results'], ['gloss_jobs'], ['glossreview'], ['booknames'],
  ['calls_only'], ['shelf'], ['builds'], ['pairing'], ['door'], ['identity']];

journey('sync: two computers together', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  const waiting = [...FILES], text = b => new TextDecoder().decode(b);
  const one = async () => {
    for (let f; (f = waiting.shift());) {
      const r = await new Deno.Command(PY, {args: ['tests/smart/two_computers.py', ...f], cwd: ROOT}).output();
      let got = {checks: [], skipped: []};
      try { got = JSON.parse(text(r.stdout).trim().split('\n').at(-1)); } catch { /* said below */ }
      t.ok(r.code === 0 && got.checks.length + got.skipped.length > 0, 'it ran: ' + f.join(' '), text(r.stderr).slice(-900));
      for (const c of got.checks) t.ok(c.ok, c.name, c.seen);
      for (const s of got.skipped) console.log('   not asked here: ' + s);
    }
  };
  await Promise.all(Array.from({length: AT_ONCE}, one));
});
