// SPDX-License-Identifier: GPL-3.0-or-later
/* A COMPUTER GETS A PAIRED COMPUTER'S PRACTICE PACK; A PACK IS DELETED (a0.8.2; docs/words.md "The pack on a device",
   "A computer gets one too", "Deleting a pack").

   The owner: "shouldn't a computer connected to another who built a [pack] in the words door, be able to sync
   (basically acquire) that built [pack] the same way an android device would?" -- and "another missing thing is the
   ability to delete a built [pack] (currently we can only rebuild it)".

   Two REAL computers (tests/sync_harness.py), paired over TLS through Settings -> Devices' own routes.  A holds
   tests/words_fixture.py's Italian-English pack (no pack is built from the real corpora); B has none and no sentences.
   Driven in Chromium on B's pair page, at a computer's width and a phone's (a browser on a computer's Parseh is the
   computer):

   a  after a sync, B's pair page says A has the pack already built, with "Get it from A · <size>" as the primary
      button, and getting the sentences to build one here beside it, not primary;
   b  the tap fetches it: "Ready, built on A and fetched <day>", no Get it from A any more (it is the very pack),
      and "Delete the practice pack…" on its own button;
   c  A builds the pack again; B's next sync brings it by itself (the words counted), no question;
   d  Delete: a sheet says what stays (progress, settings, sentences), Keep it leaves the pack, Delete it removes the
      file, a word's progress stays on disk, and the page offers "Get it from A" again;
   e  the next sync does not bring it back by itself.

     deno run --allow-all tests/words_pack_computers.mjs        (CHROME_BIN, PARSEH_PYTHON; WPC_SHOTS=<dir> keeps the shots) */
import { chromium } from 'npm:playwright-core@1.52.0';

const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'parseh-wpc-'});
const SHOTS = Deno.env.get('WPC_SHOTS') || '';
let passed = 0;
const failed = [];
const check = (v, m) => { if (v) { passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
function freePort() {
  const l = Deno.listen({hostname: '127.0.0.1', port: 0});
  const p = l.addr.port;
  l.close();
  return p;
}
function start(name) {
  const tree = `${TMP}/${name}`, port = freePort();
  Deno.mkdirSync(tree);
  const proc = new Deno.Command(PY, {args: ['tests/sync_harness.py', 'serve', tree, String(port)],
    env: {PARSEH_PARENT_PID: String(Deno.pid)}, stdout: 'null',
    stderr: 'piped'}).spawn();
  proc.stderr.pipeTo(Deno.openSync(`${TMP}/${name}.err`, {write: true, create: true}).writable);
  return {name, tree, port, proc};
}
async function call(inst, method, route, body) {
  const r = await fetch(`http://127.0.0.1:${inst.port}${route}`, method === 'GET' ? {} : {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  return {status: r.status, j: await r.json().catch(() => ({}))};
}
async function up(inst) {
  for (let i = 0; i < 300; i++) {
    try { const r = await call(inst, 'POST', '/settings/api/devices/state'); if (r.status === 200 && r.j.this.key) return; }
    catch (_) { /* not yet */ }
    await sleep(300);
  }
  throw new Error(inst.name + ' never came up: ' + TMP);
}
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('waited ' + ms + ' ms for ' + what);
    await sleep(300);
  }
}
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}
const exists = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };
const state = inst => call(inst, 'GET', '/words/api/state?code=it&gloss=en').then(r => r.j);
async function syncB() {
  // the partner's own sync status on Devices (lib/devicespage.py: status.partners[id], its state and last_ok)
  const st = async () => (((await call(B, 'POST', '/settings/api/devices/overview')).j.status || {}).partners || {})[aId] || {};
  const before = (await st()).last_ok || 0;
  await call(B, 'POST', '/settings/api/devices/sync-now', {partner: aId});
  await until(async () => { const s = await st(); return (s.last_ok || 0) !== before && s.state !== 'running'; },
    60000, "B's sync with A to end");
}

const A = start('A');
const B = start('B');
let browser, aId;
try {
  await up(A); await up(B);
  // the server's own lib/, as the toolbox serves it from its root (tests/sync_jobs_page.mjs does the same)
  for (const i of [A, B]) Deno.symlinkSync(`${root}/lib`, `${i.tree}/root/lib`);
  const offer = (await call(A, 'POST', '/settings/api/devices/pair-start')).j;
  const paired = await call(B, 'POST', '/settings/api/devices/pair-enter',
    {code: offer.said, address: `127.0.0.1:${A.port}`, fingerprint: offer.fingerprint});
  check(paired.status === 200, 'B paired with A, two computers');
  aId = paired.j.partner && paired.j.partner.id;
  await py(['tests/app_device.py', 'words-pack', `${A.tree}/corpus/it-en.words.db`, '0']);
  const PACK = `${B.tree}/corpus/it-en.words.db`;

  await syncB();
  const s0 = await until(async () => { const s = await state(B); return s.offers && s.offers.length ? s : null; }, 30000,
    "B's pair state to list A's offer");
  check(!s0.device && s0.offers[0].id === aId, 'B is a computer, and its pair state lists A as offering the pack');
  // A's name as B's partners' list says it (both installs of this harness carry this machine's host name)
  const AN = s0.offers[0].name;
  check(!exists(PACK), 'the sync did not bring a pair B lacks by itself');

  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const errors = [];
  for (const [form, view] of [['computer', {width: 1280, height: 860}], ['phone', {width: 390, height: 844}]]) {
    const page = await browser.newPage({viewport: view});
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(`http://localhost:${B.port}/words/it-en/`);
    await page.waitForSelector('[data-status] [data-wd-get]', {timeout: 20000}).catch(async e => {
      if (SHOTS) await page.screenshot({path: `${SHOTS}/${form}-FAILED.png`, fullPage: true});
      throw Error(e.message.split('\n')[0] + ' -- ' + page.url() + ' -- the card says: ' +
        (await page.locator('[data-status]').innerText().catch(() => '(no card)')).replace(/\s+/g, ' ') +
        ' -- errors: ' + errors.join(' / '));
    });
    // a
    const get = page.locator('[data-wd-get]');
    check(await get.count() === 1 && (await get.innerText()).startsWith('Get it from ' + AN + ' · '), form + ': "Get it from <A> · <size>": ' + await get.innerText());
    check(await get.evaluate(b => b.classList.contains('wd-primary')), form + ': it is the primary button');
    const said = await page.locator('[data-pack-state="missing"]').innerText();
    check(/already built/.test(said) && /get the sentences and build one here/.test(said), form + ': the card says A has it built, or build one here: ' + said);
    const corpusBtn = page.locator('[data-get-corpus]');
    check(await corpusBtn.count() === 1 && !(await corpusBtn.evaluate(b => b.classList.contains('wd-primary'))),
      form + ': getting the sentences stays beside it, not primary');
    check((await page.locator('[data-status] .wd-primary').count()) === 1, form + ': one primary button on the card');
    check(await page.evaluate(() => { const g = document.querySelector('[data-wd-get]'), c = document.querySelector('[data-get-corpus]');
      return !!(g.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING); }), form + ': the primary button comes first');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/${form}-a-offered.png`, fullPage: true});
    if (form === 'phone') { await page.close(); continue; }
    // b
    await get.click();
    await until(async () => exists(PACK), 30000, 'the pack on B');
    await page.waitForSelector('[data-pack-state="current"]', {timeout: 20000});
    const ready = await page.locator('[data-pack-state="current"]').innerText();
    check(ready.startsWith('Ready, built on ' + AN + ' and fetched'), 'the card says where it came from: ' + ready);
    check(await page.locator('[data-wd-get]').count() === 0, 'no "Get it from A" any more: B holds that very pack');
    check(await page.locator('[data-wd-pack-delete]').count() === 1, '"Delete the practice pack…" on its own button');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/${form}-b-fetched.png`, fullPage: true});
    // c
    const before = (await state(B)).pack.words;
    await py(['tests/app_device.py', 'words-pack', `${A.tree}/corpus/it-en.words.db`, '2']);
    await syncB();
    const after = await until(async () => { const s = await state(B); return s.pack.words === before + 2 ? s : null; }, 30000,
      "A's newer pack on B");
    check(after.pack.state === 'current' && after.pack.fetched_from_id === aId, "the next sync brought A's newer pack, unasked");
    // c2 (a0.8.3, the brief's section 3): the pack A made was built by older rules (its meta `rules`, carried inside
    // it) and A offers nothing newer: B, a computer, can build it again from sentences of its own -- the page says why
    // and offers it on a button (B has no sentences: "Get the sentences and build", primary), never a command
    const rulesOf = v => py(['-c', 'import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); ' +
      'c.execute("UPDATE meta SET value = ? WHERE key = \'rules\'", (sys.argv[2],)); c.commit()', PACK, String(v)]);
    await rulesOf(1);
    await page.reload();
    const old = page.locator('[data-pack-state="behind"]');
    await old.waitFor({timeout: 20000});
    const oldSaid = await old.innerText();
    check(await old.getAttribute('data-pack-action') === 'build' && /a0\.8\.3 rules/.test(oldSaid) &&
      /needs the sentences/.test(oldSaid), 'a pack A built by older rules: behind, built again here, and why: ' + oldSaid);
    const again = page.locator('[data-status] [data-get-corpus][data-and-build]');
    check(await again.count() === 1 && await again.evaluate(b => b.tagName === 'BUTTON' && b.classList.contains('wd-primary')),
      'the way to build it again is a button on the page, the primary one: ' + await again.innerText().catch(() => ''));
    check(!/python|install\.sh|\$ /.test(await page.locator('[data-status]').innerText()), 'and no command to copy');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/${form}-c2-old-rules.png`, fullPage: true});
    const rulesNow = await new Deno.Command(PY, {args: ['-c', 'import sys; sys.path.insert(0, "lib"); import wordpack; print(wordpack.PACK_RULES)'],
      stdout: 'piped'}).output();
    await rulesOf(new TextDecoder().decode(rulesNow.stdout).trim());
    // d
    Deno.mkdirSync(`${B.tree}/words/it-en/schedule`, {recursive: true});
    const SCHED = `${B.tree}/words/it-en/schedule/cane.json`;
    Deno.writeTextFileSync(SCHED, JSON.stringify({head: 'cane', state: {state: 'review', reps: 1}}));
    await page.reload();
    await page.waitForSelector('[data-wd-pack-delete]', {timeout: 20000});
    await page.click('[data-wd-pack-delete]');
    const sheet = page.locator('.wd-sheet');
    await sheet.waitFor({timeout: 5000});
    const words = await sheet.innerText();
    check(/Delete the practice pack\?/.test(words) && /What you learned stays/.test(words) && /settings/.test(words),
      'the sheet says what stays: ' + words.replace(/\s+/g, ' '));
    check(!/sentences stay|its sentences|reading help/.test(words), 'and promises no sentences B does not have');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/${form}-d-sheet.png`});
    await sheet.locator('button', {hasText: 'Keep it'}).click();
    check(exists(PACK), 'Keep it leaves the pack');
    await page.click('[data-wd-pack-delete]');
    await page.locator('[data-wd-pack-delete-go]').click();
    await until(async () => !exists(PACK), 10000, 'the pack gone');
    check(!exists(PACK), 'Delete it removes the pack');
    check(exists(SCHED), "a word's progress stays");
    await page.waitForSelector('[data-status] [data-wd-get]', {timeout: 20000});
    check((await page.locator('[data-wd-get]').innerText()).startsWith('Get it from ' + AN), 'the page offers "Get it from <A>" again');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/${form}-d-deleted.png`, fullPage: true});
    // e
    await syncB();
    check(!exists(PACK), 'the next sync does not bring it back by itself');
    await page.close();
  }
  check(errors.length === 0, 'no error in the pages: ' + errors.join(' / '));
} catch (e) {
  failed.push(String(e && e.stack || e));
  console.log('  FAIL', e);
} finally {
  if (browser) await browser.close();
  for (const i of [A, B]) { try { i.proc.kill('SIGTERM'); await i.proc.status; } catch (_) { /* gone */ } }
  if (!Deno.env.get('KEEP_WPC')) await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\n${passed} passed, ${failed.length} failed`);
Deno.exit(failed.length ? 1 : 0);
