// SPDX-License-Identifier: GPL-3.0-or-later
// The toolbox's own tests (tests/lib/check.mjs, a0.8.7 tests rework B1).  Run:
//   CHROME_BIN=… deno test --allow-all tests/lib/check_test.mjs
// Each test is written against the weakness the browser audit counted (TODOs/tests-audit/AUDIT-browser.md, W1–W13):
// the wait that passes at once, the timeout that is thrown away, the check that says nothing of what it saw, the
// tap that lands on whatever covers its target.  The pages here are made with setContent ON PURPOSE: what is tested
// is the toolbox, not Parseh.
import { chromium } from 'npm:playwright-core@1.52.0';
import * as C from './check.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
// four plain asserts of the test's own (no download: only what the suites already use)
function assertEquals(a, b, m = '') {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${m} got ${JSON.stringify(a)} want ${JSON.stringify(b)}`);
}
function assertMatch(s, re) { if (!re.test(s)) throw new Error(`${JSON.stringify(s)} does not match ${re}`); }
function assertThrows(fn, _cls, has) {
  try { fn(); } catch (e) { if (has && !String(e.message).includes(has)) throw new Error(`threw ${JSON.stringify(e.message)}, wanted ${JSON.stringify(has)}`); return e; }
  throw new Error('did not throw');
}
async function assertRejects(fn, _cls, has) {
  try { await fn(); } catch (e) { if (has && !String(e.message).includes(has)) throw new Error(`rejected with ${JSON.stringify(e.message)}, wanted ${JSON.stringify(has)}`); return e; }
  throw new Error('did not reject');
}

// ---------------------------------------------------------------- until

Deno.test('until returns the first truthy value', async () => {
  let n = 0;
  const v = await C.until(() => ++n >= 3 && n, 'n to reach 3', {ms: 2000, every: 5});
  assertEquals(v, 3);
});

Deno.test('until awaits an async function (on this side a Promise is the normal answer)', async () => {
  let n = 0;
  assertEquals(await C.until(async () => { await sleep(1); return ++n >= 2 ? 'yes' : ''; }, 'two', {ms: 2000, every: 5}), 'yes');
});

Deno.test('until ALWAYS throws on timeout, naming what it waited for and the last thing it saw', async () => {
  const e = await assertRejects(() => C.until(() => ({state: 'busy'}) && false || '', 'the job to end', {ms: 120, every: 20}));
  assertMatch(e.message, /FAIL: waited 120 ms for the job to end/);
  assertMatch(e.message, /last saw: ""/);
  const e2 = await assertRejects(() => C.until(() => 0, 'zero to be truthy', {ms: 60, every: 10, show: () => 'the box says Working'}));
  assertMatch(e2.message, /the box says Working/);
});

Deno.test('until says the last error when the function kept throwing', async () => {
  const e = await assertRejects(() => C.until(() => { throw new Error('Execution context was destroyed'); }, 'a page', {ms: 60, every: 10}));
  assertMatch(e.message, /last error: Error: Execution context was destroyed/);
});

Deno.test('until refuses no description', async () => {
  await assertRejects(() => C.until(() => true), Error, 'says what it waits for');
});

// ---------------------------------------------------------------- helper

Deno.test('helper: a program run to its end; a failure or a missing product is said AT ONCE, with its stderr', async () => {
  const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
  const d = await Deno.makeTempDir({prefix: 'check-helper-'});
  try {
    const ok = await C.helper('a file made', PY, ['-c', 'import sys; open(sys.argv[1], "w").write("x"); print("made")', d + '/f'],
                              {makes: d + '/f'});
    assertEquals(ok.out.trim(), 'made', 'its stdout is given back');
    // the class the old lane met (app_restart's backup): the helper failed, and nothing looked
    const e = await assertRejects(() => C.helper('the backup file', PY, ['-c', 'import appmode_not_here'], {makes: d + '/b.zip'}));
    assertEquals(/FAIL: the backup file: .* ended with code 1/.test(e.message) && /No module named 'appmode_not_here'/.test(e.message),
                 true, 'it names the helper, its code and the end of its stderr: ' + e.message);
    // ended well, and the file it was to make is not there (or empty)
    const e2 = await assertRejects(() => C.helper('the zip', PY, ['-c', 'open(__import__("sys").argv[1], "w")', d + '/empty'], {makes: d + '/empty'}));
    assertEquals(/did not make .*empty/.test(e2.message), true, e2.message);
    await assertRejects(() => C.helper('', PY, ['-c', 'pass']), Error, 'says what it');
  } finally { await Deno.remove(d, {recursive: true}); }
});

// ---------------------------------------------------------------- changed

Deno.test('changed cannot be true at once: the value read before the action is the baseline', async () => {
  let v = 'a';
  setTimeout(() => { v = 'b'; }, 40);
  assertEquals(await C.changed(() => v, 'v to change', {ms: 2000, every: 5}), 'b');
  // nothing changes: a value that is already "what we want" is NOT enough
  const e = await assertRejects(() => C.changed(() => 'done', 'the state to change', {ms: 60, every: 10}));
  assertMatch(e.message, /still "done"/);
});

Deno.test('changed with `to`: changed AND what is wanted (an intermediate value is passed over)', async () => {
  let v = 0;
  const t = setInterval(() => v++, 10);
  try { assertEquals(await C.changed(() => v, 'v past 5', {to: x => x > 5, ms: 2000, every: 5}) > 5, true); }
  finally { clearInterval(t); }
});

Deno.test('watch: the baseline taken before the gesture, the wait after it', async () => {
  let v = 1;
  const w = await C.watch(() => v, 'v');
  v = 2;                                           // the gesture, done before anyone waits
  assertEquals(await w.changed({ms: 500, every: 5}), 2);
});

Deno.test('still waits until the value has stood still', async () => {
  let v = 0;
  const t = setInterval(() => { if (v < 5) v++; }, 15);
  try { assertEquals(await C.still(() => v, 'v to settle', {quiet: 80, ms: 3000, every: 10}), 5); }
  finally { clearInterval(t); }
  const e = await assertRejects(() => { let x = 0; return C.still(() => x++, 'a counter to settle', {quiet: 50, ms: 120, every: 10}); });
  assertMatch(e.message, /never stood still/);
});

// ---------------------------------------------------------------- assertions

Deno.test('eq prints got and want; has prints what it looked in', () => {
  const t = C.checks('t', {quiet: true});
  t.eq([1, 2], [1, 2], 'same list');
  const e = assertThrows(() => t.eq({a: 1}, {a: 2}, 'the object'));
  assertMatch(e.message, /FAIL: the object\n\s+got  \{"a":1\}\n\s+want \{"a":2\}/);
  const h = assertThrows(() => t.has('Not studied yet', 'Studied', 'the line'));
  assertMatch(h.message, /wanted "Studied" in "Not studied yet"/);
  t.has('abc', /b/, 'a pattern');
  t.lacks('abc', 'z', 'no z');
  assertThrows(() => t.lacks('abc', 'b', 'no b'), Error, 'did not want "b"');
  assertEquals(t.passed, 3);
});

Deno.test('assert wants a message, and prints what it saw', () => {
  const t = C.checks('t', {quiet: true});
  assertThrows(() => t.assert(true), Error, 'a check says what it checks');
  const e = assertThrows(() => t.assert(false, 'the bar is shown', {display: 'none'}));
  assertMatch(e.message, /FAIL: the bar is shown\n\s+saw  \{"display":"none"\}/);
  assertThrows(() => t.assert(Promise.resolve(true), 'a promise'), Error, 'was given a Promise');
});

Deno.test('near and the counts', () => {
  const t = C.checks('t', {quiet: true});
  t.near(10.2, 10, 0.5, 'close');
  assertThrows(() => t.near(11, 10, 0.5, 'far'), Error, 'got  11');
  assertEquals(t.passed, 1);
});

// ---------------------------------------------------------------- the exit codes

Deno.test('the verdict: 0 green, 1 red, 77 skipped', () => {
  assertEquals(C.EXIT, {green: 0, red: 1, skipped: 77});
  const t = C.checks('t', {quiet: true});
  assertEquals(t.code(), 1, 'no check at all is red: a suite that checked nothing did not pass');
  t.eq(1, 1, 'one');
  assertEquals(t.code(), 0);
  t.failed('a part red, kept going');
  assertEquals(t.code(), 1);
  t.failed('FAIL: a thrown check, caught by the suite');
  assertEquals(t.failures, ['a part red, kept going', 'a thrown check, caught by the suite'], 'FAIL: is said once, not twice');
});

Deno.test('a check skipped with its reason: the suite goes on, and ends 77, never 0', () => {
  const t = C.checks('t', {quiet: true});
  t.eq(1, 1, 'one ran');
  t.skipped('the WebKit form', 'no WebKit on this computer');
  t.eq(2, 2, 'another ran after it');
  assertEquals(t.code(), 77, 'skipped in part: 77');
  assertEquals(t.counts(), {passed: 2, failed: 0, skipped: 1});
  assertEquals(t.skips, [{test: 'the WebKit form', reason: 'no WebKit on this computer'}]);
  t.failed('then one failed');
  assertEquals(t.code(), 1, 'a red outweighs a skip');
  const w = C.checks('w', {quiet: true});
  w.skipped('everything', 'no xelatex');
  assertEquals(w.code(), 77, 'skipped whole: 77 too');
  let threw = null;
  try { w.skipped('a check', ''); } catch (e) { threw = e.message; }
  assertEquals(/says why/.test(threw || ''), true, 'a skip without a reason is refused');
});

Deno.test('done() ends with one COUNTS line the runner reads, and each SKIP: line', async () => {
  const src = `import * as C from ${JSON.stringify(new URL('./check.mjs', import.meta.url).href)};
C.eq(1, 1, 'ran'); C.skipped('the phone', 'no phone here'); C.done();`;
  const f = await Deno.makeTempFile({suffix: '.mjs'});
  await Deno.writeTextFile(f, src);
  const out = await new Deno.Command(Deno.execPath(), {args: ['run', '--allow-all', f], stdout: 'piped', stderr: 'piped'}).output();
  await Deno.remove(f);
  const text = new TextDecoder().decode(out.stdout);
  assertEquals(out.code, 77);
  assertEquals(text.includes('SKIP: the phone: no phone here'), true, text);
  assertEquals(text.trim().split('\n').pop(), 'COUNTS {"passed":1,"failed":0,"skipped":1}');
});

// ---------------------------------------------------------------- the page

const CHROME = Deno.env.get('CHROME_BIN');
const withPage = fn => async () => {
  if (!CHROME) throw new Error('CHROME_BIN is not set: the gesture tests need a Chromium');
  const browser = await chromium.launch({executablePath: CHROME, headless: true});
  try {
    const ctx = await browser.newContext({viewport: {width: 600, height: 400}, hasTouch: true});
    await fn(await ctx.newPage());
  } finally { await browser.close(); }
};

const PAGE = `<!doctype html><style>body{margin:0;font:16px sans-serif}
  #go{position:absolute;left:20px;top:20px;width:120px;height:40px}
  #cover{position:absolute;left:0;top:0;width:200px;height:100px;background:#eee8}
  #moving{position:absolute;left:300px;top:20px;width:80px;height:40px;transition:left .3s linear}
</style><button id=go onclick="this.textContent='pressed'">Go</button><div id=cover></div>
<button id=moving onclick="this.textContent='hit'">Move</button><button id=far style="margin-top:900px">Far</button>`;

Deno.test('onPage refuses an async predicate (Playwright takes its Promise for a yes)', withPage(async page => {
  await page.setContent('<p>x</p>');
  await assertRejects(() => C.onPage(page, async () => false, null, 'never'), Error, 'returns a Promise');
}));

Deno.test('onPage throws with the last value it saw in the page', withPage(async page => {
  await page.setContent('<p id=s>Working</p>');
  const e = await assertRejects(() => C.onPage(page, () => document.getElementById('s').textContent === 'Done', null,
                                               'the line to say Done', {ms: 150, show: () => page.textContent('#s')}));
  assertMatch(e.message, /last saw: false; Working/);
  setTimeout(() => page.evaluate(() => { document.getElementById('s').textContent = 'Done'; }), 50);
  assertEquals(await C.onPage(page, () => document.getElementById('s').textContent === 'Done', null, 'Done', {ms: 3000}), true);
}));

Deno.test('tap refuses a target covered by another element, and names what covers it', withPage(async page => {
  await page.setContent(PAGE);
  const e = await assertRejects(() => C.tap(page, '#go', 'Go'));
  assertMatch(e.message, /Go: the point .* is covered by div#cover/);
  assertEquals(await page.textContent('#go'), 'Go', 'nothing was pressed');
  await page.evaluate(() => document.getElementById('cover').remove());
  await C.tap(page, '#go', 'Go');
  assertEquals(await page.textContent('#go'), 'pressed');
}));

Deno.test('click waits for a moving target to stand still, scrolls to one far down', withPage(async page => {
  await page.setContent(PAGE);
  await page.evaluate(() => { document.getElementById('moving').style.left = '450px'; });
  await C.click(page, '#moving', 'the moving button');
  assertEquals(await page.textContent('#moving'), 'hit');
  await C.click(page, '#far', 'Far');
  assertEquals(await page.evaluate(() => scrollY > 0), true);
}));

Deno.test('a gesture on nothing says so', withPage(async page => {
  await page.setContent('<p>none</p>');
  const e = await assertRejects(() => C.tap(page, '#absent', 'the absent button', {ms: 200}));
  assertMatch(e.message, /the absent button: #absent is not on the page/);
}));

Deno.test('the trap onPage refuses is real: Playwright waitForFunction(async () => false) returns at once', withPage(async page => {
  await page.setContent('<p>x</p>');
  const t0 = Date.now();
  let threw = false;
  try { await page.waitForFunction(async () => false, null, {timeout: 3000}); } catch (_) { threw = true; }
  assertEquals({threw, quick: Date.now() - t0 < 1500}, {threw: false, quick: true},
               'an always-false async predicate "passed" without waiting');
}));

Deno.test('number: a measurement written for the run\'s record (PARSEH_NUMBERS), and printed', async () => {
  const f = await Deno.makeTempFile({dir: Deno.env.get('TMPDIR') || '/tmp'});
  const was = Deno.env.get('PARSEH_NUMBERS');
  Deno.env.set('PARSEH_NUMBERS', f);
  try {
    await C.number('first frame', 412.5, 'ms', {bound: 1000});
    await C.number('tap to sheet', 80, 'ms');
    const lines = (await Deno.readTextFile(f)).trim().split('\n').map(l => JSON.parse(l));
    assertEquals(lines, [{name: 'first frame', value: 412.5, unit: 'ms', bound: 1000}, {name: 'tap to sheet', value: 80, unit: 'ms'}]);
    await assertRejects(() => C.number('nothing', NaN, 'ms'), Error, 'a number');
  } finally {
    if (was === undefined) Deno.env.delete('PARSEH_NUMBERS'); else Deno.env.set('PARSEH_NUMBERS', was);
    await Deno.remove(f);
  }
});

// ---------------------------------------------------------------- the soft check (the old suites' check(cond, m))

Deno.test('check is soft: a failure is recorded, the suite goes on, and done() would be red', () => {
  const t = C.checks('soft', {quiet: true});
  t.check(1 === 1, 'one is one');
  t.check(1 === 2, 'one is two', {one: 1});
  t.check(true, 'after the failure, still checking');
  assertEquals(t.counts(), {passed: 2, failed: 1, skipped: 0});
  assertMatch(t.failures[0], /one is two {2}\(saw \{"one":1\}\)/);
  assertEquals(t.code(), C.EXIT.red);
});

Deno.test('check refuses a Promise and a missing message', () => {
  const t = C.checks('soft', {quiet: true});
  assertThrows(() => t.check(Promise.resolve(true), 'a promise'), Error, 'was given a Promise');
  assertThrows(() => t.check(true), Error, 'a check says what it checks');
});

Deno.test('a check over an empty list is marked: the every of its own statement, not one elsewhere', () => {
  const t = C.checks('e', {quiet: true}), rows = [], full = [1];
  t.assert(rows.every(r => r > 1), 'no rows');
  assertEquals(t.empty, 1);
  t.check(true && rows
    .every(r => r > 1), 'on the next line');
  assertEquals(t.empty, 2);
  t.assert(full.every(r => r === 1), 'one row');
  assertEquals(t.empty, 2);
  const before = rows.every(r => r);
  t.assert(before, 'read before the check');
  assertEquals([t.empty, t.passed], [2, 4]);
});
