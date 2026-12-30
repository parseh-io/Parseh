// SPDX-License-Identifier: GPL-3.0-or-later
/* A DEVICE ASKS A COMPUTER FOR A VIDEO'S WORDS AND A PERSON THERE RECORDS IT: tests/app_jobs.mjs, part B, word for word, in the computer's own time.
   The browser's MediaRecorder hears a tab as it plays: no clock of a test's is heard by it.  So its limits are the computer's own seconds
   too: what a real recorder is given to hear lasts as long as it lasts, and a limit counted in any other time would measure something else.  The suite's other parts ride on the test's clock
   (tests/smart/carries.txt), and leave this one here. */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, '');
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";

journey('sync: a video recorded by a person at the other computer', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  const r = await new Deno.Command('deno', {args: ['run', '-A', '--quiet', 'tests/app_jobs.mjs'], cwd: ROOT, env: {JOBS_PART: 'B'}}).output();
  const text = b => new TextDecoder().decode(b), said = text(r.stdout) + '\n' + text(r.stderr), lines = said.split('\n');
  for (const l of lines) { const m = /^ {2}(ok|FAIL) (.*)$/.exec(l); if (m) t.ok(m[1] === 'ok', m[2], said.slice(-900)); }
  t.ok(r.code === 0 && lines.some(l => /^COUNTS \{"passed":[1-9]/.test(l)), 'it ran to its end', said.slice(-1500));
});
