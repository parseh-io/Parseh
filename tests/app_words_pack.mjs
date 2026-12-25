// SPDX-License-Identifier: GPL-3.0-or-later
/* PACKS ASSEMBLED ON A COMPUTER, SENT WITH THE SYNC; WORDS' PROGRESS BOTH WAYS (a0.8.0, the brief after the second
   evaluation, workstream 6; docs/words.md "The pack on a device", docs/sync.md "Practice packs ride the pull").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode, its pages at a phone's width, and a COMPUTER
   beside it over TLS, paired through Settings -> Devices.  The computer's practice pack of Italian-English is
   tests/words_fixture.py's (no pack is built from the real corpora); "the computer builds it again" is a newer
   fixture pack put in place with one rename, as its build does.

   6.1  the device offers no build: no "Build" button, no "Get the sentences here", nothing that only serves a
        build -- though the device holds that pair's sentences (the reading help's), which on the computer draw
        the build, the collections and "Get the sentences again" (checked there first, so each absence can fail);
        its build route refuses; a pair no computer has says in one plain line where a pack comes from;
   W4   the pack the sync brought has few sentences (its meta's figures under the line): the device's pair page
        says so, as the computer's does; the computer's next pack is over the line, and the line goes with it;
   6.2  the pair the device lacks is listed under the computer's name with its size and the room left, and
        fetched on a tap; the computer builds it again: the next sync brings it under an OPEN STUDY PAGE, which
        goes on answering, with one line on Devices and no question, the words answered before scheduled as
        they were; too little room holds it back (said on the pair's page and on Devices), and "Sync now" on the
        pair's page brings it once there is room; with the computer away (SIGSTOP: silence, not refusal) the
        pair's page still opens at once;
   6.3  words answered on the device are on the computer after a sync, and back; the same word answered on
        both: the newest answer holds on both; a sentence flagged bad on the device is blocked on the
        computer; the pair's settings changed on both: the newer holds on both, nothing asked, one line.

     deno run --allow-all tests/app_words_pack.mjs */
import { startDevice } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(300);
  }
}
const read = async p => { try { return await Deno.readTextFile(p); } catch (_) { return null; } };
const json = async p => { const t = await read(p); return t == null ? null : JSON.parse(t); };
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return JSON.parse(new TextDecoder().decode(out.stdout).trim().split('\n').pop());
}

const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', keep: !!Deno.env.get('KEEP_RUN')});
const PT = dev.run + '/partner', DT = dev.tree;
const PACK = '/corpus/it-en.words.db', SCHED = '/words/it-en/schedule/';
// what only serves a build (lib/words.js status() and sourcesCard()): never on a device's pages (the brief's 6.1)
const BUILD_ONLY = ['[data-wd-build]', '[data-wd-build-freq]', '[data-wd-build-dict]', '[data-get-corpus]', '[data-get-again]',
                    '[data-get-again-failed]', '[data-corpus-collections]', '[data-wd-freq-get]', '[data-wd-dict-get]'];
let desk;
try {
  // the computer's pack, before the pairing
  // (under the line of a pair with few sentences: its builder's figures, 18 of the 20 words of levels 1-3)
  const first = await py(['tests/app_device.py', 'words-pack', PT + PACK, '0', 'under']);
  // German's sentences on both, as the reading help fetches them, fetched with a collection Words no longer uses
  // (lib/wordspage.py corpus_state `changed`): on a computer they draw the build, the collections and "Get the
  // sentences again"
  for (const root of [DT, PT])
    await py(['tests/app_device.py', 'corpus', root + '/corpus/de-en.db', JSON.stringify({wikivoyage: {state: 'taken'}})]);
  /* ---------------- the device before any pairing: the pack's card only, and the way to pair ---------------- */
  // (the UI review's decision 3, 2026-12-05): a device with no pack shows the practice pack's card only -- here, with no
  // computer paired, "Pair a computer" to Settings -> Your computers; none of the cards that need a pack
  const NEEDS_PACK = ['[data-wd-sources]', '[data-wd-machine-card]', '.wd-settings', '[data-wd-placement]', '[data-levels]', '[data-study]'];
  {
    const p0 = dev.page || await dev.newPage('phone');
    dev.page = p0;
    await dev.open('/words/it-en/');
    await p0.waitForSelector('[data-pack-state="missing"]');
    check(/No computer is paired with this device yet/.test(await p0.locator('[data-wd-unpaired]').textContent()),
      'unpaired: the card says no computer is paired -- ' + await p0.locator('[data-wd-unpaired]').textContent());
    const pairBtn = p0.locator('a[data-wd-pair]');
    check(await pairBtn.textContent() === 'Pair a computer' && await pairBtn.getAttribute('href') === '/m/settings/devices/',
      'and offers "Pair a computer", to Settings -> Your computers');
    for (const sel of NEEDS_PACK) check(await p0.locator(sel).count() === 0, 'unpaired, no pack: no ' + sel);
    check(await p0.locator('[data-no-pictures]').count() === 0, 'nor the pictograms\' line: it waits for the pack too');
    await pairBtn.tap();
    await p0.waitForURL(/\/m\/settings\/devices\/$/);
    await until(() => p0.locator('body').textContent().then(t => /Your computers/.test(t)), 15000, 'Settings -> Your computers');
    check(true, 'the button opens Settings -> Your computers');
    // the hub: each language's two names apart, and nothing here yet
    await dev.open('/words/?all');
    await p0.waitForSelector('.wd-langs a.wd-lang');
    // (a row whose English name is its own -- English -- says it once since a0.8.5's look-and-use review)
    const touching = await p0.evaluate(() => [...document.querySelectorAll('.wd-langs a.wd-lang')].filter(a => a.querySelector('.wd-name')).map(a =>
      a.querySelector('.wd-name').getBoundingClientRect().left - a.querySelector('.wd-native').getBoundingClientRect().right).filter(g => g < 4));
    check(touching.length === 0, 'the hub on a device: each language\'s own name and its English one apart');
    check(await p0.locator('[data-hub-state]').count() === 0, 'and no row says a pack is here or offered');
  }
  check((await dev.pair()).body.ok, 'paired the device with the computer');
  const me = (await dev.partnerPost('/settings/api/devices/state')).body.this;
  const PC = me.name;
  const devGet = async path => (await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  const PB = 'https://127.0.0.1:' + dev.partnerPort;

  // ONE SYNC, started by the device as "Sync now" does, waited for to its end
  async function syncNow() {
    const before = Date.now() / 1000;
    const r = await dev.devicePost('/settings/api/devices/sync-now', {});
    if (r.status !== 200) throw Error('sync-now: ' + JSON.stringify(r));
    return await until(async () => {
      const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
      const ps = Object.values((st && st.partners) || {});
      return ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before) ? ps[0] : null;
    }, 120000, 'a sync to its end');
  }
  await syncNow();

  /* ---------------- 6.1: a device never builds ---------------- */
  console.log('6.1 a device never builds');
  {
    // first the computer, with the same sentences: what the device must not show is drawn there
    const pc = await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 800}});
    const pcPage = await pc.newPage();
    await pcPage.goto(PB + '/words/de-en/');
    await pcPage.waitForSelector('[data-status] [data-pack-state="missing"]');
    for (const sel of ['[data-wd-build]', '[data-corpus-collections]', '[data-get-again-failed]'])
      check(await pcPage.locator(sel).count() === 1, 'the computer, with German\'s sentences: ' + sel + ' is drawn there');
    await pc.close();
  }
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  await dev.open('/words/de-en/');
  await page.waitForSelector('[data-pack-state="missing"]');
  check(await page.locator('[data-wd-no-offer]').count() === 1,
    'a pair no computer has: one plain line -- ' + (await page.locator('[data-wd-no-offer]').textContent()));
  check(new RegExp('made on a computer, and comes to this device from a paired one\\. ' + PC +
    ' has offered none for German glossed in English so far: build it there').test(await page.locator('[data-wd-no-offer]').textContent()),
    'it says that a practice pack is made on a computer, that ' + PC + ' has none for German, and what to do there');
  await page.waitForResponse(r => /\/words\/api\/reach/.test(r.url()), {timeout: 15000}).catch(() => null);
  await sleep(300);
  check(await page.locator('[data-wd-away]').isHidden(), PC + ' answers: nothing says it does not');
  for (const sel of NEEDS_PACK) check(await page.locator(sel).count() === 0, 'paired, no pack: no ' + sel + ' (the pack\'s card only)');
  for (const sel of BUILD_ONLY)
    check(await page.locator(sel).count() === 0, 'no ' + sel + ' on the device, though German\'s sentences are here');
  const refused = await dev.devicePost('/words/api/build', {code: 'it', gloss: 'en'});
  check(refused.status === 409 && /made on a computer/.test(refused.body.error), 'its build route refuses: ' + refused.body.error);

  /* ---------------- 6.2: offered, fetched on a tap ---------------- */
  console.log('6.2 the pack comes from the computer');
  // the hub first: the Italian row says the computer offers its pack, with its size (the UI review's finding 2)
  await dev.open('/words/?all');
  await page.waitForSelector('.wd-langs a.wd-lang');
  const offRow = await page.locator('a.wd-lang[href="/words/it-en/"] [data-hub-state="offered"]').textContent().catch(() => '');
  check(offRow.startsWith('a pack on ' + PC + ' · ') && /\d KB$/.test(offRow), 'the hub\'s Italian row: ' + offRow);
  await dev.open('/words/it-en/');
  const get = page.locator('[data-wd-get]');
  await get.waitFor();
  const label = await get.textContent();
  check(label.includes('Get it from ' + PC) && /· \d+ KB/.test(label), 'listed under the computer\'s name with its size: "' + label + '"');
  check(/has [\d.]+\s[KMG]?B free/.test(await page.locator('[data-room]').textContent()), 'and the room left: ' +
    await page.locator('[data-room]').textContent());
  check(await page.locator('[data-wd-build]').count() === 0, 'and no build');
  await get.click();
  await page.waitForSelector('[data-pack-state="current"]', {timeout: 60000});
  const ready = await page.locator('[data-pack-state="current"]').textContent();
  check(ready.includes('built on ' + PC), 'the pack is here, said as built on the computer: ' + ready);
  check(!(await Deno.stat(DT + '/corpus/it-en.db').catch(() => null)), 'the device holds the pack, not the sentences');
  // W4: the pack that came has few sentences (its builder's figures, carried in it): said here as on the computer
  const few = page.locator('[data-status] [data-few-sentences]');
  check(await few.count() === 1 && /18 of the 20 words of levels 1 to 3 \(90 %\) have three sentences or more/.test(await few.textContent()),
    'the pack the sync brought has few sentences, and the device\'s pair page says so: ' + (await few.textContent().catch(() => '')).replace(/\s+/g, ' '));
  for (const sel of BUILD_ONLY) check(await page.locator(sel).count() === 0, 'with the pack here: still no ' + sel);
  {
    // A PACK BUILT BY OLDER RULES (a0.8.3, the brief's section 3; wordjobs.pack_state action "maker"): the rules travel
    // inside the pack's meta, the computer offers nothing newer, and a device cannot build -- the page says in a plain
    // sentence that the computer must assemble it again, and offers no button for it
    const rules = v => py(['-c', 'import sqlite3, sys; sys.path.insert(0, "lib"); import wordpack; ' +
      'c = sqlite3.connect(sys.argv[1]); c.execute("UPDATE meta SET value = ? WHERE key = \'rules\'", ' +
      '(sys.argv[2] or str(wordpack.PACK_RULES),)); c.commit(); print("{}")', DT + PACK, v]);
    await rules('1');
    await dev.open('/words/it-en/');
    const old = page.locator('[data-pack-state="behind"]');
    await old.waitFor();
    const said = (await old.textContent()).replace(/\s+/g, ' ');
    check(await old.getAttribute('data-pack-action') === 'maker' && /a0\.8\.3 rules/.test(said) &&
      said.includes(PC + ' must assemble it again, and the new one comes with the sync. It still works.'),
      'a pack its computer built by older rules: the device says the computer must assemble it again: ' + said);
    const buttons = await page.locator('[data-status] button').evaluateAll(bs => bs.map(b => b.textContent.trim()));
    check(!buttons.some(t => /build|assemble|sync/i.test(t)) && await page.locator('[data-wd-sync]').count() === 0,
      'and offers no button for it: ' + JSON.stringify(buttons));
    for (const sel of BUILD_ONLY) check(await page.locator(sel).count() === 0, 'nor anything of a build: ' + sel);
    await rules('');
  }
  // UX review 12: a pack fetched on a tap was settled by nobody: no line of it under Settled by sync
  const tapped = ((await dev.devicePost('/settings/api/devices/overview')).body.settled || []).filter(e => /^pack/.test(e.what));
  check(tapped.length === 0, 'a pack fetched on a tap has no line under Settled by sync: ' + JSON.stringify(tapped.map(e => e.what)));
  for (const sel of ['[data-wd-sources]', '.wd-settings', '[data-wd-placement]', '[data-levels]'])
    check(await page.locator(sel).count() === 1, 'with the pack here, the cards that need it come: ' + sel);
  {
    // the hub says what is here (the UI review's finding 2): the Italian pack
    await dev.open('/words/?all');
    await page.waitForSelector('.wd-langs a.wd-lang');
    check(await page.locator('a.wd-lang[href="/words/it-en/"] [data-hub-state="pack"]').count() === 1,
      'the hub\'s Italian row says its pack is here: ' + await page.locator('a.wd-lang[href="/words/it-en/"]').textContent());
  }

  /* ---------------- 6.3: answers both ways ---------------- */
  console.log('6.3 progress both ways');
  const cur = pg => pg.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
  const seq = pg => pg.evaluate(() => window.ParsehWords && ParsehWords.study ? ParsehWords.study.seq() : 0);
  async function answer(pg, good = true) {
    // the exercise on screen, answered as a finger does; -> its unit
    const r = await until(() => cur(pg), 15000, 'an exercise');
    const ex = pg.locator('#study-stage .exercise').first();
    const prim = await ex.getAttribute('data-primitive');
    if (prim === 'flashcard') {
      await pg.locator('#btn-show').click();
      await pg.locator('#rating-bar [data-rating="' + (good ? 'good' : 'again') + '"]').click();
    } else if (prim === 'choice') {
      await pg.locator('#study-stage .ex-option[data-correct="' + (good ? 1 : 0) + '"]').first().click();
      await pg.locator('#btn-check').click();
    } else if (await pg.locator('#study-stage .ex-bank').count()) {
      await pg.locator('#study-stage .ex-blank').first().click();
      const picks = pg.locator('#study-stage .ex-cloud .ex-cloud-pick');
      await picks.first().waitFor();
      const words = (await picks.allTextContents()).map(s => s.trim());
      const i = good ? words.indexOf(r.answer) : words.findIndex(x => x !== r.answer);
      await picks.nth(Math.max(0, i)).click();
      await pg.locator('#btn-check').click();
    } else if (await pg.locator('#study-stage .exercise input[type=text], #study-stage .exercise input:not([type])').count()) {
      // a typed answer: the word typed in
      await pg.locator('#study-stage .exercise input[type=text], #study-stage .exercise input:not([type])').first().fill(good ? r.answer : 'zzz');
      await pg.locator('#btn-check').click();
    } else {
      // an exercise a finger answers otherwise (the placement, a typed answer): skipped, as a finger may
      const n = await seq(pg);
      await pg.locator('#btn-skip').click();
      await until(async () => (await seq(pg)) > n, 15000, 'the page after a skipped ' + prim);
      return null;
    }
    await until(() => pg.locator('#study-result').isVisible(), 8000, 'the verdict');
    return r;
  }
  async function next(pg) {
    const s = await seq(pg);
    await pg.locator('#btn-next').click();
    await until(async () => (await seq(pg)) > s && await cur(pg), 15000, 'the next exercise').catch(async e => {
      console.log('# the page: ' + (await pg.locator('main').innerText()).replace(/\s+/g, ' ').slice(0, 600));
      throw e;
    });
  }
  const study = page;
  await dev.open('/words/it-en/study');
  const onDevice = [];
  for (let i = 0; i < 12 && onDevice.length < 3; i++) {
    const r = await answer(study);
    if (r) { onDevice.push(r.unit); await next(study); }
  }
  const fileOf = u => encodeURIComponent(u).replace(/[!'()*~]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase()) + '.json';
  const devHist = async u => ((await json(DT + SCHED + fileOf(u))) || {}).history || [];
  const pcHist = async u => ((await json(PT + SCHED + fileOf(u))) || {}).history || [];
  check((await devHist(onDevice[0])).length === 1, 'answered on the device: ' + onDevice.join(', '));
  await syncNow();
  for (const u of onDevice) {
    const [d, p] = [await devHist(u), await pcHist(u)];
    check(p.length === d.length && JSON.stringify(p) === JSON.stringify(d), 'on the computer after a sync: ' + u + ' ' + JSON.stringify(p.map(h => h.at)));
  }

  // the same word on both: the device answers one more word and does not sync yet; the
  // computer meets that word (new there too) and answers it later: the newest answer
  let onBoth = null;
  for (let i = 0; i < 8 && !onBoth; i++) {
    const r = await answer(study);
    if (r) onBoth = r.unit;
  }
  if (onBoth) {
    // an answer is kept when the page moves on from it
    await study.locator('#btn-next').click();
    await until(async () => (await devHist(onBoth)).length > 0, 8000, 'the device\'s answer to ' + onBoth + ' kept');
  }
  check(!!onBoth, 'one more word answered on the device, not synced yet: ' + onBoth);
  const ctx = await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 800}});
  desk = await ctx.newPage();
  desk.errors = [];
  desk.on('pageerror', e => desk.errors.push(e.message));
  await desk.goto(PB + '/words/it-en/study');
  let onPc = null;
  for (let i = 0; i < 16 && !onPc; i++) {
    const r = await until(() => cur(desk), 15000, 'an exercise on the computer');
    const good = r.unit !== onBoth;
    const done = await answer(desk, good);
    if (!done) continue;
    if (!good) { onPc = r.unit; break; }
    await next(desk);
  }
  check(onPc === onBoth, 'the computer met ' + onBoth + ' and answered it there, later (again)');
  await desk.locator('#btn-next').click();
  await until(async () => (await pcHist(onPc)).length > 0, 8000, 'the computer\'s answer to ' + onPc + ' kept');
  const older = (await devHist(onBoth)).at(-1), newest = (await pcHist(onPc)).at(-1);
  check(older.at < newest.at && older.rating !== newest.rating, 'two answers to one word: the device\'s ' + older.at + ' ' + older.rating + ', the computer\'s ' + newest.at + ' ' + newest.rating);
  await syncNow();
  const both = [await devHist(onPc), await pcHist(onPc)];
  check(JSON.stringify(both[0].at(-1)) === JSON.stringify(newest) && JSON.stringify(both[1].at(-1)) === JSON.stringify(newest),
    'the same word answered on both: the newest answer (the computer\'s, ' + newest.at + ', ' + newest.rating + ') holds on both');
  const pcOnly = [];
  for (const f of await Array.fromAsync(Deno.readDir(PT + SCHED))) {
    if (!(await read(DT + SCHED + f.name))) pcOnly.push(f.name);
  }
  check(pcOnly.length === 0, 'every word answered on the computer is on the device after a sync');

  // a sentence flagged bad on the device
  await dev.open('/words/it-en/study');
  let withSentence = null;
  for (let i = 0; i < 10 && !withSentence; i++) {
    const r = await until(() => cur(study), 15000, 'an exercise');
    if (r.sentence) { withSentence = r; break; }
    const sq = await seq(study);
    await study.locator('#btn-skip').click();
    await until(async () => (await seq(study)) > sq && await cur(study), 15000, 'the exercise after a skip');
  }
  check(!!withSentence, 'an exercise made from a sentence, on the device: ' + (withSentence && withSentence.sentence));
  await study.locator('#btn-origin').click();
  await study.locator('.wd-sheet [data-bad]').click();
  await until(() => study.locator('.wd-toast').textContent().then(t => /will not be used again/.test(t)), 8000, 'the bad sentence\'s line');
  await syncNow();
  const blocked = (await json(PT + '/words/it-en/blocked.json')) || {};
  check(Object.keys(blocked.refs || {}).includes(withSentence.sentence), 'the computer\'s list of bad sentences has it: ' + JSON.stringify(Object.keys(blocked.refs || {})));
  const word = await desk.evaluate(async ([u]) => (await fetch('/words/api/word?code=it&gloss=en&key=' + encodeURIComponent(u))).json(), [withSentence.unit]);
  check((word.sentences || []).some(s => s.ref === withSentence.sentence && s.blocked), 'and the computer\'s word page shows it blocked: it is gone from its exercises');

  // the pair's settings, changed on both: the newer holds, nothing asked
  async function setNewPerDay(pg, url, n) {
    await pg.goto(url);
    await pg.waitForSelector('.wd-settings');
    await pg.locator('.wd-settings summary').click();
    const box = pg.locator('[data-setting="new_per_day"] input');
    await box.fill(String(n));
    await box.press('Tab');
    await until(() => pg.locator('.wd-toast').textContent().then(t => /Saved/.test(t)).catch(() => false), 8000, 'Saved.');
  }
  await setNewPerDay(study, dev.base + '/words/it-en/', 7);
  // the device's change is in its change log before the computer's is made (the editor's check, other-version,
  // records the unit's change at once: synclog.refresh): which is newer is then the order of the two changes,
  // never the clock between two processes
  const ov0 = await dev.devicePost('/settings/api/devices/other-version', {unit: 'wordpair:it-en'});
  check(ov0.status === 200, 'the device\'s change is recorded in its own log');
  await setNewPerDay(desk, PB + '/words/it-en/', 9);
  const perDay = async root => ((await json(root + '/words/it-en/pair.json')) || {}).settings?.new_per_day;
  check(await perDay(DT) === 7 && await perDay(PT) === 9, 'the pair\'s settings changed on both: 7 new words a day on the device, 9 on the computer');
  await syncNow();
  check(await perDay(DT) === 9 && await perDay(PT) === 9, 'after a sync the newer (the computer\'s, 9) holds on both');
  const ov = (await dev.devicePost('/settings/api/devices/overview')).body;
  check(ov.status.pending === 0, 'nothing asked (no pending case)');
  const line = (ov.settled || []).find(e => e.unit === 'wordpair:it-en');
  check(line && line.what === 'newer' && !line.here_won, 'one line under Settled by sync: ' + JSON.stringify(line && {what: line.what, title: line.title}));
  // UX review 12, on the device's page: the line in plain words with its time, and Put this device's back -- which
  // puts the device's 7 back, as the device's own change, which then syncs like any other
  await dev.open('/m/settings/devices/');
  const pairLine = page.locator(`#as-devices li[data-settled="${line.id}"]`);
  await pairLine.waitFor({timeout: 15000});
  check(/was changed here and on .*\. The change on .* is newer, so it replaced this device’s, which is kept for a day\./.test(await pairLine.locator('.as-settled-line').textContent()),
    'the device says it in the computer\'s words: ' + await pairLine.locator('.as-settled-line').textContent());
  check(/^(today|yesterday) \d\d:\d\d$/.test((await pairLine.locator('[data-settled-at]').textContent()).trim()), 'with a short time');
  await pairLine.locator('[data-settled-put-back]').click();
  await until(async () => await perDay(DT) === 7, 15000, 'the device\'s version put back');
  check(true, 'Put this device\'s back on the device brings its 7 back');
  await syncNow();
  check(await perDay(PT) === 7, 'and the computer takes it at the next sync, as the device\'s change');

  /* ---------------- 6.2: built again; replaced under an open study page ---------------- */
  console.log('6.2 the computer builds it again: the next sync brings it, under an open study page');
  const kept = {};
  for (const u of onDevice) kept[u] = await read(DT + SCHED + fileOf(u));
  await dev.open('/words/it-en/study');
  await until(() => cur(study), 15000, 'an exercise on the open study page');
  study.errors = study.errors || [];
  const errorsBefore = (study.errors || []).length;
  const madeBefore = (await devGet('/words/api/state?code=it&gloss=en')).pack;
  // The device's own page is open BEFORE the computer builds again, and every line its computer's card shows is
  // written down as it shows (UX review 12: the card said "0 received" for the sync that brought a pack).  Under load
  // the device's own sync (the put-back's "a change here") may be the one that brings the pack, and the Sync now
  // asked meanwhile is its session's next step, or a sync of its own after it: the card shows the line when each
  // session ends -- the session's whole count (syncexchange._in_session) -- so the check waits for that event.
  const look = await dev.newPage('phone');
  await look.goto(dev.base + '/m/settings/devices/');
  const card = look.locator('#as-devices [data-partner]').first();
  await card.waitFor();
  // the whole page is watched, the card read afresh each time: it is drawn first from what the last launch knew
  // (lib/lastknown.py) and drawn again, a new element, by this launch's answer
  await look.evaluate(() => {
    window.__cardLines = [];
    const note = () => { const el = document.querySelector('#as-devices [data-partner]');
      const t = el ? el.innerText.replace(/\s+/g, ' ') : '';
      if (t && window.__cardLines[window.__cardLines.length - 1] !== t) window.__cardLines.push(t); };
    note();
    new MutationObserver(note).observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true});
  });
  // (over the line this time: the line goes with the pack it was about)
  const rebuilt = await py(['tests/app_device.py', 'words-pack', PT + PACK, '3', 'over']);
  await syncNow();
  {
    await until(async () => (await devGet('/words/api/state?code=it&gloss=en')).pack.words === madeBefore.words + 3,
                60000, 'the rebuilt pack on the device');
    const shown = () => look.evaluate(() => window.__cardLines);
    await until(async () => (await shown()).some(t => /\b[1-9]\d* received\b/.test(t)), 30000,
                'the card showing the line of the sync that brought it').catch(async e => {
      throw Error(e.message + ': ' + JSON.stringify(await shown())); });
    const rline = (await shown()).filter(t => /\breceived\b/.test(t)).find(t => !/\b0 received\b/.test(t)).replace(/^.*(?:Forget|Remove)… /, '');
    check(/\b1 received\b/.test(rline), 'the computer\'s card counts the pack the sync brought: ' + rline);
    await look.context().close();
  }
  const after = (await devGet('/words/api/state?code=it&gloss=en')).pack;
  check(after.words === madeBefore.words + 3 && after.state === 'current', 'the device has the new pack: ' + madeBefore.words + ' -> ' + after.words + ' words, ' + after.state);
  check(madeBefore.few_sentences && madeBefore.few_sentences.usable === 18 && after.few_sentences === null,
    'the old pack had few sentences, the new one over the line has not: ' + JSON.stringify([madeBefore.few_sentences, after.few_sentences]));
  const ov2 = (await dev.devicePost('/settings/api/devices/overview')).body;
  const packLine = (ov2.settled || []).find(e => e.what === 'pack');
  check(packLine && packLine.size === rebuilt.size, 'one line on Devices with its size: ' + JSON.stringify(packLine && {title: packLine.title, size: packLine.size}));
  check(ov2.status.pending === 0, 'and no question');
  // the page open meanwhile goes on: answered, the next one drawn from the new pack
  await answer(study);
  await next(study);
  await answer(study);
  check((study.errors || []).length === errorsBefore, 'the open study page went on answering across the replacement, with no error');
  for (const u of onDevice) {
    const now = JSON.parse(await read(DT + SCHED + fileOf(u)));
    const was = JSON.parse(kept[u]);
    check(JSON.stringify(now.history.slice(0, was.history.length)) === JSON.stringify(was.history),
      'the word answered before keeps its schedule: ' + u);
  }
  await dev.open('/m/settings/devices/');
  const said = page.locator('#as-devices [data-settled-what="pack"]');
  await said.waitFor({timeout: 15000});
  console.log('#', await said.textContent());
  check(new RegExp('^The Italian–English practice pack came from ' + PC + ' in its newer version \\(\\d+ KB\\)\\.$').test(await said.locator('.as-settled-line').textContent()),
    'Settings → Your computers on the device says it, with the size: ' + await said.locator('.as-settled-line').textContent());
  check(await page.locator('#as-devices [data-settled-what^="pack"]').count() === 1, 'one pack line: the tap made none');

  /* ---------------- 6.2: too little room ---------------- */
  console.log('6.2 too little room: held, said, and brought by the next sync');
  await Deno.writeTextFile(DT + '/free-bytes', '1000');
  await py(['tests/app_device.py', 'words-pack', PT + PACK, '5']);
  await syncNow();
  await dev.open('/words/it-en/');
  const behind = page.locator('[data-pack-state="behind"]');
  await behind.waitFor();
  check(/too little room/.test(await behind.textContent()) && (await behind.getAttribute('data-pack-action')) === 'sync',
    'the pair\'s page says it is behind, and why: ' + await behind.textContent());
  check(await page.locator('[data-few-sentences]').count() === 0, 'the pack here, over the line, says nothing of few sentences');
  const held = ((await dev.devicePost('/settings/api/devices/overview')).body.settled || []).find(e => e.what === 'pack-held');
  check(held && /too little room/.test(held.why), 'and Devices says it: ' + (held && held.why));
  // UX review 12: on the device's page in sentences, not a chain of colons, with the place to make room
  await dev.open('/m/settings/devices/');
  const heldLine = page.locator('#as-devices [data-settled-what="pack-held"]');
  await heldLine.waitFor({timeout: 15000});
  const heldText = await heldLine.locator('.as-settled-line').textContent();
  check(new RegExp('^The Italian–English practice pack has a newer version on ' + PC + ', which did not come\\. There is too little room on this device \\(the pack needs about .* free while it arrives, and .* are free\\)\\. The next sync tries again\\.$').test(heldText),
    'the held line in sentences: ' + heldText);
  await heldLine.locator('[data-settled-holds]').click();
  await page.waitForSelector('#as-holds.as-open', {timeout: 10000});
  check(await page.locator('#as-h-holds').textContent() === 'What this device holds', '“What this device holds” opens the place to make room');
  await dev.open('/words/it-en/');
  check((await devGet('/words/api/state?code=it&gloss=en')).pack.words === after.words, 'the pack here is as it was');
  await Deno.remove(DT + '/free-bytes');
  const sn = page.locator('[data-wd-sync]');
  check((await sn.textContent()) === 'Sync now with ' + PC, 'with "' + await sn.textContent() + '"');
  await sn.click();
  await until(async () => (await devGet('/words/api/state?code=it&gloss=en')).pack.words === madeBefore.words + 5, 120000, 'the pack after Sync now');
  check(true, 'Sync now on the pair\'s page brought it once there was room');
  // the pack is in place a moment before the sync's step says so on Devices
  let ov3 = [];
  await until(async () => {
    ov3 = (await dev.devicePost('/settings/api/devices/overview')).body.settled || [];
    return !ov3.some(e => e.what === 'pack-held');
  }, 15000, 'the held line gone').catch(() => {});
  check(!ov3.some(e => e.what === 'pack-held'), 'and the held line is gone: ' + JSON.stringify(ov3.map(e => e.what)));

  /* ---------------- the computer away: silence ---------------- */
  console.log('the computer away (SIGSTOP)');
  dev.partnerAway();
  try {
    const t0 = Date.now();
    await dev.open('/words/de-en/');
    await page.waitForSelector('[data-pack-state]', {timeout: 10000});
    check(Date.now() - t0 < 10000, 'with the computer silent, a pair\'s page still opens at once (' + (Date.now() - t0) + ' ms): it waits on no computer');
    // and then says the computer does not answer just now (the UI review's decision 3)
    const away = page.locator('[data-wd-away]');
    await away.waitFor({state: 'visible', timeout: 15000});
    check((await away.textContent()).startsWith(PC + ' does not answer just now'), 'and then says so: ' + await away.textContent());
  } finally {
    dev.partnerBack();
  }
  check((page.errors || []).length === 0, 'no page error on the device: ' + JSON.stringify(page.errors || []));
  check(desk.errors.length === 0, 'no page error on the computer: ' + JSON.stringify(desk.errors));
  console.log(`\nall ${n} checks passed`);
} finally {
  if (desk) await desk.context().close().catch(() => {});
  await dev.close();
}
