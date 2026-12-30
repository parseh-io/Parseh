// SPDX-License-Identifier: GPL-3.0-or-later
import { assert, check, done, failed, helper } from './lib/check.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/smart_tests.mjs
//
// THE SMART TESTS, IN THE BROWSER SUITES' RUN (a0.8.8; tests/smart/README.md): every function's test, every page's and
// every journey of tests/smart/, started by their own runner, each check said here by its name, so the whole check before
// a release counts them and keeps what a red saw.  For one of them while it is written: python3 tests/smart/run.py <name>.
Deno.chdir(await Deno.realPath(new URL('..', import.meta.url)));
const tmp = await Deno.makeTempDir({prefix: 'smart-'}), record = tmp + '/record.json';
let why = '';
try { await helper('the smart tests', Deno.env.get('PARSEH_PYTHON') || 'python3', ['tests/smart/run.py', '--journeys', '--record', record]); }
catch (e) { why = String(e.message || e); }                 // a red: each is said below, by its own name
const rec = await Deno.readTextFile(record).then(JSON.parse, () => null);
if (!rec) failed('the smart tests ran and wrote their record: ' + why);
else {
  assert(rec.said.length > 0, 'the smart tests are there');
  for (const t of rec.said) for (const c of t.checks) check(c.ok, `${t.kind} ${t.test}: ${c.name}`, c.seen);
  console.log('seconds: ' + JSON.stringify(rec.seconds));
}
await Deno.remove(tmp, {recursive: true});
done();
