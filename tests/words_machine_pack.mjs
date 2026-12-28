// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PACK CARRIES THE COMPUTER'S MACHINE READINGS (a0.8.3, the owner's decision of 2026-12-12; lib/wordmachine.py,
   docs/words.md "A machine's reading of a source 5 sentence").

   Two REAL installs (tests/lib/applaunch.mjs): a COMPUTER with a translator that runs on it (the tests' made-up
   tests/fixtures/translators/fixedline.py, registered by its environment alone), and a DEVICE in the app mode at a
   phone's width with NO translator at all, paired through Settings -> Devices.  The computer's Italian-English pack is
   tests/words_fixture.py's, with its three sentences nobody translated.

   a  the device gets the pack on a tap: its pair page says the pack carries no machine's reading and where they are
      made; nothing offered there;
   b  the computer's pair page says the same facts and offers "Make the machine's readings with <translator> · 3
      sentences" on its own button; the memory rule refuses (the translator says memory is short): the piece says it in
      words, with Start again; once memory is there, Start again reads; Stop between two sentences keeps what was read
      ("1 of 3"); Start again goes on; the computer restarted in the middle: it goes on by itself ("Resumed after
      Parseh restarted") and ends; the card then says the pack carries 3 readings, by whom, on which day, how much room,
      and offers nothing;
   c  the next sync carries the pack to the device by itself; there, with no translator, the pair page says the same
      facts and offers nothing; the study page's press draws the computer's line at once, credited to the translator,
      with that translator's own caution, and no translation asked of anybody; the ⓘ sheet says it was made on the
      computer when the pack was assembled and is kept in the pack.

     deno run --allow-all tests/words_machine_pack.mjs        (CHROME_BIN, PARSEH_PYTHON) */
import { startDevice } from './lib/applaunch.mjs';
import { assert, until, failed, done } from './lib/check.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return JSON.parse(new TextDecoder().decode(out.stdout).trim().split('\n').pop());
}

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const FIXED = ROOT + '/tests/fixtures/translators/fixedline.py';
const LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
const NAME = 'The made-up translator of the tests';
const OWN = "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.";
const home = Deno.env.get('HOME');
const run = `${Deno.env.get('TMPDIR') || home + '/.cache/parseh-tests-tmp'}/run-wmp-${Math.random().toString(16).slice(2, 10)}`;
const CTL = run + '/translator';
await Deno.mkdir(CTL, {recursive: true});
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', run, keep: !!Deno.env.get('KEEP_RUN'),
  partnerEnv: {PARSEH_TRANSLATORS: FIXED, PARSEH_FIXEDLINE_CONTROL: CTL, PARSEH_WORDMACHINE_BATCH: '1'}});
const PT = dev.run + '/partner';
const PB = 'https://127.0.0.1:' + dev.partnerPort;
let desk;
try {
  await py(['tests/app_device.py', 'words-pack', PT + '/corpus/it-en.words.db', '0', 'solo']);
  assert((await dev.pair()).body.ok, 'paired the device with the computer');
  const PC = (await dev.partnerPost('/settings/api/devices/state')).body.this.name;
  async function syncNow() {
    const before = Date.now() / 1000;
    const r = await dev.devicePost('/settings/api/devices/sync-now', {});
    if (r.status !== 200) throw Error('sync-now: ' + JSON.stringify(r));
    return await until(async () => {
      const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
      const ps = Object.values((st && st.partners) || {});
      return ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before) ? ps[0] : null;
    }, 'a sync to its end', {ms: 120000});
  }
  await syncNow();

  /* ---------------- a: the device takes the pack, with no readings yet ---------------- */
  console.log('a  the device, before the readings');
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  const asked = [];
  page.on('request', q => { if (/\/mt\/api\/translate/.test(q.url())) asked.push(q.url()); });
  await dev.open('/words/it-en/');
  await page.locator('[data-wd-get]').first().click();
  await page.waitForSelector('[data-pack-state="current"]', {timeout: 60000});
  await dev.open('/words/it-en/');
  const card = page.locator('[data-wd-machine-card]');
  await card.waitFor();
  if (!(await card.evaluate(e => e.open))) await card.locator('summary').click();
  assert(await page.locator('[data-wd-pack-machine]').getAttribute('data-wd-pack-machine') === 'none',
    'the device: the pack carries no machine reading -- ' + await page.locator('[data-wd-pack-machine]').innerText());
  assert(/made on the computer that assembles the pack( \(.+\))?, and come with it/.test(await page.locator('[data-wd-pack-machine-where]').innerText()),
    'and it says where they are made');
  assert(await page.locator('[data-wd-machine-make]').count() === 0, 'nothing offered on the device');
  assert(!(await page.evaluate(() => window.ParsehMT ? ParsehMT.has('it', 'en') : null)), 'the device has no translator for it-en');

  /* ---------------- b: the computer makes them ---------------- */
  console.log('b  the computer makes them');
  const ctx = await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 860}});
  desk = await ctx.newPage();
  desk.errors = [];
  desk.on('pageerror', e => desk.errors.push(e.message));
  const openCard = async () => {
    await desk.goto(PB + '/words/it-en/');
    const c = desk.locator('[data-wd-machine-card]');
    await c.waitFor();
    if (!(await c.evaluate(e => e.open))) await c.locator('summary').click();
    return c;
  };
  await openCard();
  const none = await desk.locator('[data-wd-machine-card]').innerText();
  assert(/carries no machine’s reading of its 3 sentences nobody translated/.test(none), 'the computer: no readings, of 3 sentences -- ' + none);
  const make = desk.locator('[data-wd-machine-make]');
  assert(await make.innerText() === 'Make the machine’s readings with ' + NAME + ' · 3 sentences',
    'its own button says what it does, with whom, and how many: ' + await make.innerText());
  // THE MEMORY RULE: refused, in words, with Start again
  await Deno.writeTextFile(CTL + '/short', '1');
  await make.click();
  const piece = desk.locator('[data-wd-machine-tasks] .ptask');
  await until(async () => (await piece.getAttribute('data-task-state')) === 'stopped', 'the refusal', {ms: 20000});
  const refused = await piece.innerText();
  assert(/needs about 3\.0 GB of memory/.test(refused) && /What was read is kept: Start again goes on from there/.test(refused),
    'short memory: said in words -- ' + refused.replace(/\s+/g, ' '));
  assert(await piece.locator('button', {hasText: 'Start again'}).count() === 1, 'with Start again');
  await Deno.remove(CTL + '/short');
  // STOP between two sentences
  await Deno.writeTextFile(CTL + '/delay', '1.5');
  await piece.locator('button', {hasText: 'Start again'}).click();
  await until(async () => (await desk.locator('[data-wd-machine-tasks] .ptask button', {hasText: 'Stop'}).count()) === 1 &&
              /1 of 3/.test(await piece.innerText()), 'the first sentence read', {ms: 20000});
  await desk.locator('[data-wd-machine-tasks] .ptask button', {hasText: 'Stop'}).click();
  await until(async () => (await piece.getAttribute('data-task-state')) === 'stopped', 'stopped', {ms: 20000});
  assert(/Stopped: [12] of 3 are here and are kept/.test(await piece.innerText()),
    'Stop keeps what was read -- ' + (await piece.innerText()).replace(/\s+/g, ' '));
  const keptPart = await Deno.stat(PT + '/corpus/it-en.words.db.machine.part').then(() => true, () => false);
  assert(keptPart, 'what was read is kept beside the pack');
  // START AGAIN, then a RESTART in the middle
  await Deno.writeTextFile(CTL + '/delay', '4');
  await piece.locator('button', {hasText: 'Start again'}).click();
  await until(async () => (await piece.getAttribute('data-task-state')) === 'running', 'running again', {ms: 10000});
  await dev.partner.stop();
  await dev.partner.start();
  await Deno.writeTextFile(CTL + '/delay', '0');
  await openCard();
  const after = await until(async () => {
    const t = await desk.locator('[data-wd-pack-machine]').innerText();
    return /carries a machine’s reading of its 3 sentences/.test(t) ? t : (await desk.reload(), await openCard(), null);
  }, 'the readings made after the restart', {ms: 60000});
  assert(after.includes(NAME) && after.includes('CC0 (a test fixture)') && /they take \d+ (KB|bytes)/.test(after) && after.includes(PC),
    'after a restart it went on by itself and ended: ' + after);
  assert(await desk.locator('[data-wd-machine-make]').count() === 0, 'and nothing more is offered');

  /* ---------------- c: the sync carries them; the device shows them ---------------- */
  console.log('c  the device, after the next sync');
  await syncNow();
  await dev.open('/words/it-en/');
  await card.waitFor();
  if (!(await card.evaluate(e => e.open))) await card.locator('summary').click();
  const there = await page.locator('[data-wd-pack-machine]').innerText();
  assert(/carries a machine’s reading of its 3 sentences nobody translated/.test(there) && there.includes(NAME),
    'the device: the pack that came with the sync carries them -- ' + there);
  assert(/with no translator needed on this device/.test(there), 'and says none is needed here');
  assert(await page.locator('[data-wd-machine-make]').count() === 0, 'nothing offered on the device');
  // THE NEW WORD IS DRAWN (a0.8.5: seeded by the day and the pair's answers), as tests/mt_seam.mjs steers it: another
  // word of the topic, written as a review due far ahead with k answers behind it, moves the pair's seed until the
  // device's own `next` names forno (asked through the device's page: the app mode answers only its own pages)
  for (let k = 0; k < 60; k++) {
    const old = '2026-01-10T09:00:00+00:00';
    await Deno.mkdir(`${dev.tree}/words/it-en/schedule`, {recursive: true});
    await Deno.writeTextFile(`${dev.tree}/words/it-en/schedule/riva.json`, JSON.stringify({head: 'riva', trans: '', level: 1,
      rank: 40, introduced: old, state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5,
        reps: 6, lapses: 0, last_review: old},
      history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))}));
    const nx = await page.evaluate(() => fetch('/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code: 'it', gloss: 'en', filter: {topic: 'noun.artifact'}})}).then(q => q.json()));
    if (nx && nx.unit === 'forno') break;
  }
  await dev.open('/words/it-en/study?topic=noun.artifact');
  const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 'an exercise', {ms: 20000});
  assert(r.unit === 'forno' && r.machine && r.machine.stored === LINE, 'forno, from a sentence nobody translated, its reading in the pack');
  const go = page.locator('[data-wd-machine-go]');
  if (r.machine.when === 'after') {
    // the meaning choice: offered once answered, since it would give the answer away
    assert(await go.count() === 0, 'a meaning choice: no button before the answer');
    await page.locator('#study-stage .ex-option').first().click();
    await page.locator('#btn-check').click();
  }
  {
    await go.waitFor();
    await go.click();
    const line = page.locator('[data-wd-machine-line]');
    await line.waitFor();
    assert(await line.locator('bdi').innerText() === LINE, 'the press draws the computer\'s line');
    assert(await page.locator('[data-wd-machine-by]').innerText() === 'Made by ' + NAME + '.', 'credited to its translator');
    assert(await page.locator('[data-wd-machine-line] [data-wd-machine-warn]').innerText() === OWN, 'with that translator\'s own caution');
    assert(asked.length === 0, 'and no translation was asked of anybody');
    await page.locator('#btn-origin').click();
    const credit = await page.locator('[data-wd-machine-credit]').innerText();
    assert(credit.includes(NAME) && credit.includes('CC0 (a test fixture)') && credit.includes('Made on ' + PC) &&
          /when the pack was assembled, and kept in the pack/.test(credit) && credit.includes(OWN),
      'the ⓘ sheet: who made it, its licence, where and when, its caution -- ' + credit);
  }
  assert(!desk.errors.length, 'no page error on the computer: ' + desk.errors.join('; '));
} catch (e) {
  failed(String(e.stack || e));
} finally {
  if (desk) await desk.context().close().catch(() => {});
  await dev.close();
}
done();
