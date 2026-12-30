// SPDX-License-Identifier: GPL-3.0-or-later
// Needs: dict:fa, corpus:fa-en.db
//   (what the set-up must hold: tests/run_browser.py reads it)
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, until, sleep, skip, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 GLOSSCOUNT_DATA=<dir with dict/> \
//      GLOSSCOUNT_SENTENCES=<dir with fa-en.db> deno run --allow-all tests/glosscount_page.mjs
//
// HOW COMMON EACH MEANING IS, FROM THE READING HELP (a0.8.7, lib/glosscount.py, lib/glosscount.js).  The real
// serve.main over a temporary tree (tests/glossjob_harness.py), its dictionaries linked from GLOSSCOUNT_DATA and the
// count reading A SMALL FIXED PART of GLOSSCOUNT_SENTENCES' collection (some 12,000 pairs, the same every run: the real
// lib/glosscorpus.compile runs over them).  The whole of the full set-up's, 523,000 pairs, took 11 to 13 minutes of a
// 15-minute limit; what only its size reached is held by tests/test_glosscorpus_processes.py (LargeCollection).  Every action
// the page's own: the Persian card's row says what the count is and how long, Count starts it, its progress shows,
// Stop stops it with what was read kept, Go on finishes it, and the row says "Counted on <date>"; a language (no
// sentences) is refused with the row that fetches them; nothing starts by itself on a load; light and dark, 1280 and
// 390.  Then the same tree as a device in the app mode: the row only reads, with no button.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
// unset, the copy's own: its dict/ (both set-ups lay it) and its corpus/ (the full set-up's sentence collections)
const isFile = f => { try { return Deno.statSync(f).isFile; } catch (_) { return false; } };
const DATA = Deno.env.get('GLOSSCOUNT_DATA') || (isFile(root + '/dict/fa.db') ? root : '');
const SENT = Deno.env.get('GLOSSCOUNT_SENTENCES') || (isFile(root + '/corpus/fa-en.db') ? root + '/corpus' : '');
const SHOTS = Deno.env.get('GLOSSCOUNT_SHOTS') || '';
const td = new TextDecoder();
if (!DATA || !SENT)      // the part is absent on this computer: skipped whole, saying so (exit 77)
  skip('no ' + (DATA ? 'sentence collection (corpus/fa-en.db, the full set-up\'s)' : 'dictionary (dict/fa.db)') +
       ' here, and GLOSSCOUNT_DATA / GLOSSCOUNT_SENTENCES unset');
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: false});
  console.log('  shot', `${SHOTS}/${name}.png`);
}
const TMP = await Deno.makeTempDir({prefix: 'parseh-glosscount-', dir: Deno.env.get('TMPDIR') || undefined});
const b = await run(PY, ['tests/glossjob_harness.py', 'build', TMP]);
if (b.code) throw Error(b.err);
// THE PART: one pair in so many through the whole collection, so that each of its own collections is in it, its short
// sentences and its long.  Some 12,000 are three full chunks of the reading (glosscorpus.CHUNK) and the start of a
// fourth: Stop, heard as the first is kept, always finds others unread
const PART = TMP + '/sentences';
await Deno.mkdir(PART);
const p = await run(PY, ['-c', `import sqlite3, sys
src, dst = sys.argv[1:]
c = sqlite3.connect(dst, uri=True)
c.execute("ATTACH ? AS whole", ("file:%s?mode=ro" % src,))
tables = [r for r in c.execute("SELECT name, sql FROM whole.sqlite_master WHERE type = 'table' AND name IN ('pair', 'xpair')")]
step = max(1, sum(c.execute("SELECT COALESCE(MAX(id), 0) FROM whole.%s" % t).fetchone()[0] for t, _ in tables) // 12000)
n = 0
for t, sql in tables:
    c.execute(sql)
    last = c.execute("SELECT COALESCE(MAX(id), 0) FROM whole.%s" % t).fetchone()[0]
    for i in range(1, last + 1, step):
        n += c.execute("INSERT INTO main.%s SELECT * FROM whole.%s WHERE id = ?" % (t, t), (i,)).rowcount
c.commit()
print(n)`, SENT + '/fa-en.db', PART + '/fa-en.db']);
if (p.code) throw Error(p.err);
const PAIRS = +p.out;
console.log(`the part: ${PAIRS} pairs of ${SENT}/fa-en.db`);
// the computer over the tree built above (TMP, kept across its three starts), through the one launcher
async function boot(extra) {
  const lan = extra.includes('--lan');
  const srv = await startServer({harness: 'tests/glossjob_harness.py',
    args: ['serve', TMP, '{port}', '--data', DATA, '--dict-only', '--sentences', PART, ...extra], ready: '/__version',
    // only a device on the network needs what it prints (the code); a computer's run prints into nothing (with its
    // output piped and never read, the count once hung after Go on)
    stdout: lan ? 'piped' : 'null', env: lan ? {PYTHONUNBUFFERED: '1'} : {}});
  // what it prints, read as it comes: a device on the network is let in with the code it shows
  if (lan) srv.code = await until(() => (srv.log().match(/code:\s+([A-Z0-9]+-[A-Z0-9]+)/) || [])[1],
                                  'the let-in code the computer prints', {ms: 30000});
  return srv;
}
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
const errors = [];
async function open(base, width, scheme, appKey) {
  const ctx = await browser.newContext({viewport: {width, height: 900}, colorScheme: scheme});
  if (appKey) await ctx.addCookies([{name: 'parseh_app_key', value: appKey, url: base}]);
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(base + '/settings/reading-help/');
  return {ctx, page};
}
async function phoneRow(page, state, what) {
  await page.waitForFunction(() => document.querySelector('#as-reading [data-lang-card="fa"]'), null, {timeout: 30000})
    .catch(async () => { await page.screenshot({path: (Deno.env.get('TMPDIR') || '/tmp') + '/gc-phone.png'});
      throw Error('FAIL: no Persian card on ' + page.url() + ': ' + (await page.locator('body').innerText()).slice(0, 400)); });
  await page.evaluate(() => { const c = document.querySelector('#as-reading [data-lang-card="fa"]'); c.open = true; });
  await page.waitForFunction(s => s.split('|').includes((document.querySelector('[data-gc="fa-en"]') || {}).getAttribute?.('data-gc-state')),
                             state, {timeout: 20000}).catch(() => { throw Error('FAIL: ' + what); });
  assert(true, what);
}
const row = (page, pair) => page.locator(`[data-gc="${pair}"]`);
async function rowState(page, pair, pred, secs, what) {
  const end = Date.now() + secs * 1000;
  let st = '';
  while (Date.now() < end) {
    st = await row(page, pair).getAttribute('data-gc-state').catch(() => '');
    if (pred(st)) return st;
    await sleep(200);
  }
  throw Error('FAIL: ' + what + ' (state ' + st + ')');
}
async function addCard(page, code) {
  // a language with nothing on the shelf is a line among "Other languages": opened, its card is drawn
  if (await page.locator(`section.lang[data-lang-card="${code}"]`).count()) return;
  await page.locator(`[data-open="${code}"]`).first().click();
  await page.locator(`section.lang[data-lang-card="${code}"]`).waitFor();
}

let srv = await boot([]);
try {
  console.log('computer');
  let {ctx, page} = await open(srv.base, 1280, 'light');
  await row(page, 'fa-en').waitFor();
  await rowState(page, 'fa-en', s => s === 'ready', 15, 'the Persian row reads ready');
  const said = await row(page, 'fa-en').innerText();
  assert(/How common each meaning is/.test(said) && /usually/.test(said), 'the row says what it is');
  assert(/About \d+ minutes?/.test(said) && /GB of memory/.test(said), 'how long and how much memory');
  assert(/only when you press Count/.test(said), 'it says it runs only on a press');
  await sleep(1500);   // the thing held: a second and a half after the load, nothing has started by itself
  assert(await row(page, 'fa-en').getAttribute('data-gc-state') === 'ready', 'nothing started by itself on a load');
  await shot(page, 'count-ready-1280-light');
  // a language with no sentences: the first whose <code>-en.db the sentences folder given lacks (Turkish in the
  // small collection; the full set-up's corpus/ holds tr-en.db), with a dictionary in DATA so its card is drawn
  const NONE = ['tr', 'de', 'es', 'ca', 'hi', 'zh', 'ja', 'ar', 'fr', 'it'].find(c => !isFile(`${SENT}/${c}-en.db`) && isFile(`${DATA}/dict/${c}.db`));
  assert(!!NONE, 'a language with a dictionary and no sentences is there to be refused');
  await addCard(page, NONE);
  await row(page, NONE + '-en').waitFor();
  await rowState(page, NONE + '-en', s => s === 'refused', 15, `${NONE} (no sentences) is refused`);
  assert(/Sentences people translated/.test(await row(page, NONE + '-en').innerText()), 'the refusal names the row that fetches them');
  assert(await row(page, NONE + '-en').locator('button').count() === 0, 'no button where nothing can be counted');

  await row(page, 'fa-en').getByRole('button', {name: 'Count'}).click();
  await rowState(page, 'fa-en', s => s === 'running', 15, 'the count runs');
  await page.waitForFunction(() => /Reading the sentences|Pairing|Counting|Asking/.test(document.querySelector('[data-gc="fa-en"]').innerText), null, {timeout: 60000});
  assert(await row(page, 'fa-en').locator('.gc-bar').count() === 1, 'a progress bar while it runs');
  await shot(page, 'count-running-1280-light');
  await row(page, 'fa-en').getByRole('button', {name: 'Stop'}).click();
  await page.waitForFunction(() => /Stopping/.test(document.querySelector('[data-gc="fa-en"]').innerText), null, {timeout: 10000});
  assert(await row(page, 'fa-en').getByRole('button', {name: 'Stop'}).count() === 0, 'after the press it says it is stopping, with no second Stop');
  await shot(page, 'count-stopping-1280-light');
  await rowState(page, 'fa-en', s => s === 'stopped', 180, 'Stop stops it');
  assert(/what was read is kept/.test(await row(page, 'fa-en').innerText()), 'stopped: what was read is kept');
  await shot(page, 'count-stopped-1280-light');
  await page.reload();
  await rowState(page, 'fa-en', s => s === 'stopped', 15, 'still stopped after a reload (never restarted by a load)');
  await row(page, 'fa-en').getByRole('button', {name: 'Go on'}).click();
  await rowState(page, 'fa-en', s => s === 'done', 1500, 'Go on finishes it');
  const done = await row(page, 'fa-en').innerText();
  assert(/Counted on \d+ \w+ 20\d\d/.test(done), 'done with the date: ' + done.split('\n').find(l => /Counted/.test(l)));
  // what the Stop interrupted is all in the count: a side of over 60 words, or with none, is left out, and no more
  const n = await page.evaluate(async () => (await (await fetch('/lookup/api/countstate', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({code: 'fa', gloss: 'en'})})).json()).count.done.pairs);
  assert(n <= PAIRS && n > PAIRS * 0.9, `the count has the part's pairs, those read before the Stop and after it: ${n} of ${PAIRS}`);
  await shot(page, 'count-done-1280-light');
  await ctx.close();
  for (const [w, scheme] of [[390, 'dark'], [1280, 'dark'], [390, 'light']]) {
    ({ctx, page} = await open(srv.base, w, scheme));
    await rowState(page, 'fa-en', s => s === 'done', 15, `done at ${w} ${scheme}`);
    const box = await row(page, 'fa-en').boundingBox();
    const sec = await page.locator('section.lang[data-lang-card="fa"]').boundingBox();
    assert(box && sec && box.x >= sec.x - 1 && box.x + box.width <= sec.x + sec.width + 1, `the row inside its card at ${w} ${scheme}`);
    await row(page, 'fa-en').scrollIntoViewIfNeeded();
    await shot(page, `count-done-${w}-${scheme}`);
    await ctx.close();
  }
} finally {
  await srv.stop();
}

srv = await boot(['--lan']);
try {
  console.log('another device let in');
  const ctx = await browser.newContext({viewport: {width: 390, height: 900}});
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(srv.base + '/settings/reading-help/');
  // the page a device not let in is served: it types the code, as a person does
  const r = await page.evaluate(async code => (await fetch('/settings/api/pair', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({code})})).json(), srv.code);
  assert(r.ok, 'let in with the code');
  await page.goto(srv.base + '/settings/reading-help/');
  await row(page, 'fa-en').waitFor({timeout: 30000});
  await rowState(page, 'fa-en', s => s === 'done', 15, 'the device sees the count done');
  const t = await row(page, 'fa-en').innerText();
  assert(/Counted on/.test(t) && /runs on the computer/.test(t), 'it reads the count, and says it runs on the computer');
  assert(await row(page, 'fa-en').locator('button').count() === 0, 'no Count again on another device');
  const refused = await page.evaluate(async () => { const x = await fetch('/lookup/api/count', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({code: 'fa', gloss: 'en', do: 'start'})});
    return [x.status, (await x.json()).error]; });
  assert(refused[0] === 403 && /computer Parseh runs on/.test(refused[1]), 'the door refuses it there: ' + refused[1]);
  await row(page, 'fa-en').scrollIntoViewIfNeeded();
  await shot(page, 'count-letin-390-light');
  await ctx.close();
} finally {
  await srv.stop();
}

srv = await boot(['--app']);
try {
  console.log('a device in the app mode');
  const {ctx, page} = await open(srv.base, 390, 'light', 'glossjob-test-key-0123456789abcdefghij');
  const html = await page.content();
  await page.goto(srv.base + '/m/settings/reading/');
  // the app's row: since a0.8.7 part A it sends the count to a paired computer, never reads this tree's
  await phoneRow(page, 'device|done', 'the app’s Reading help draws the row');
  const tx = await page.locator('[data-gc="fa-en"]').innerText();
  const btns = await page.locator('[data-gc="fa-en"] button').allInnerTexts();
  // a0.8.7 part A (pages 2c6db7db): the app SENDS the count to a paired computer with the pair's sentences, as a job;
  // with none that accepts jobs (this harness pairs none) the row says so, counts nothing here and offers no button
  assert(/not counted here/.test(tx) && /No computer is paired with this device/.test(tx) && btns.length === 0,
         `no button in the app, and the row says no paired computer can count it (the row: ${JSON.stringify(tx)}, its buttons: ${JSON.stringify(btns)})`);
  await page.locator('[data-gc="fa-en"]').scrollIntoViewIfNeeded();
  await shot(page, 'count-app-390-light');
  await ctx.close();
} finally {
  await srv.stop();
}
await browser.close();
assert(errors.length === 0, 'no page errors ' + errors.join(' | '));
await Deno.remove(TMP, {recursive: true}).catch(() => {});
done();
