// SPDX-License-Identifier: GPL-3.0-or-later
// Browser test of Settings -> Devices (a0.7.0, lane E: lib/devicespage.py, lib/syncpage.js) against Parseh's REAL
// server on a temporary tree (tests/devices_harness.py: every store in the tree, never the checkout's config/), with
// lane C's syncrules and lane D's syncjobs as the FAKES tests/syncrules_fake.py and tests/syncjobs_fake.py:
//   a) the hub has the door; the page lists this computer, the partner, what sync settled (a0.8.0: no questions), the
//      jobs and the switches, what is held, the version kept for a day, the diff files and the build out of date
//   b) pairing: "Show a code" shows the code, the addresses and a QR code; it can be thrown away
//   c) no banner on a document's page or a book's page any more, and the out-of-date mark
//   d) "Settled by sync": a line per thing, its diff read, the version it replaced put back, a line dismissed; an
//      old question's link says there are no more questions
//   e) the delete box on the studio's library: "Delete on every device" and "Remove from this device only", the
//      second refused in words (the only copy), Cancel deletes nothing
//   f) a switch, a job cancelled, a version put back, a diff file deleted -- each from the page
//   g) the studio editor, opening while the partner has a newer version, offers "Take laptop's version" or "Keep
//      editing this one"; it holds its document while open and lets go when left; while a sync writes the document the
//      editor says so and opens by itself a moment later; a deck's options hold the deck while open
//   h) "make this computer identical": the summary first (counts, what is lost, jobs cancelled), then one button
//   i) 390 px wide: the door, the settled lines and the delete box whole on the screen, no sideways scroll
//   j) lane H: the identity made on another machine is told, with a new identity offered (and "the same computer");
//      a partner that holds little says so; one that removed this computer says so and is removed here too by a
//      button; the new identity asked in plain words, at 1280 and at 390 px, then given: the partners emptied
//   k) lane I: the third Network door (Paired computers): the paused note on Devices, the switch at 1280 and 390 px
//   l) a device's Settings -> Your computers (the app mode): Settled by sync in the computer's words, with a short
//      time, Put this device's back, Dismiss and "Show all n"; the delete box and the editor's box on a device
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/devices_page.mjs
import {chromium} from 'npm:playwright-core@1.52.0';

const root = await Deno.realPath(new URL('..', import.meta.url));
const python = Deno.env.get('PARSEH_PYTHON') || 'python3';
let passed = 0;
// GO_ON=1 (a red run: the suite against code without what it holds) says every failing check and goes on
const GO_ON = Deno.env.get('GO_ON') === '1', failed = [];
const assert = (v, m) => {
  if (!v) { if (!GO_ON) throw Error('FAIL: ' + m); failed.push(m); console.log('FAIL: ' + m); return; }
  passed++; console.log('  ok', m);
};
const eq = (a, b, m) => { if (JSON.stringify(a) !== JSON.stringify(b)) return assert(false, `${m} (got ${JSON.stringify(a)}, want ${JSON.stringify(b)})`); assert(true, m); };
const has = (t, p, m) => { if (!String(t).includes(p)) return assert(false, `${m} (wanted ${JSON.stringify(p)} in ${JSON.stringify(String(t).slice(0, 600))})`); assert(true, m); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, what, ms = 20000) {
  const end = Date.now() + ms;
  for (;;) {
    let v;
    try { v = await fn(); } catch (_) { v = false; }
    if (v) return v;
    if (Date.now() > end && GO_ON) { failed.push('timed out: ' + what); console.log('FAIL: timed out: ' + what); return null; }
    if (Date.now() > end) throw Error('FAIL: timed out: ' + what + '\n' + (globalThis.SERVER_LOG ? globalThis.SERVER_LOG().split('\n').filter(l => /lease|Traceback|Error/.test(l)).slice(-12).join('\n') : ''));
    await sleep(80);
  }
}

const work = await Deno.makeTempDir({prefix: 'parseh-devices-page-'});
const port = 20000 + Math.floor(Math.random() * 20000);
const base = `http://127.0.0.1:${port}`;
const proc = new Deno.Command(python, {args: [root + '/tests/devices_harness.py', 'serve', work, String(port)], cwd: root,
  stdin: 'null', stdout: 'piped', stderr: 'piped'}).spawn();
const log = [];
for (const s of [proc.stdout, proc.stderr]) (async () => {
  const r = s.pipeThrough(new TextDecoderStream()).getReader();
  for (;;) { const {value, done} = await r.read(); if (done) break; log.push(value); }
})();
globalThis.SERVER_LOG = () => log.join('');
const seeded = await until(() => { const l = log.join('').split('\n').find(x => x.startsWith('SEEDED ')); return l && JSON.parse(l.slice(7)); },
                           'the harness seeded the tree', 60000);
await until(async () => (await fetch(base + '/settings/api/ping')).ok, 'the server answers', 60000);
const api = async (route, body) => (await fetch(base + '/settings/api/devices/' + route, {method: 'POST',
  headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})})).json();

let appProc = null, appWork = null;
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
try {
  const ctx = await browser.newContext({acceptDownloads: true, viewport: {width: 1280, height: 900}});
  const p = await ctx.newPage();
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));

  // a) the door
  await p.goto(base + '/settings/');
  assert(await p.locator('a.door[href="/settings/devices/"]').count() === 1, 'the hub has a Devices door');
  // UX review 13: the card asks nothing ("questions" is gone since a0.8.0) and names devices too
  const card = await p.locator('a.door[href="/settings/devices/"]').innerText();
  assert(!/question|answer what/i.test(card) && /computers and devices/i.test(card), 'the Devices card names no questions: ' + JSON.stringify(card));
  // and the door row every Settings page carries says it the same way
  await p.goto(base + '/settings/devices/');
  const strip = await p.locator('a.sdoor[href="/settings/devices/"]').getAttribute('title').catch(() => null) ||
                await p.locator('a.sdoor[href="/settings/devices/"]').innerText();
  assert(!/question/i.test(strip || ''), 'the door row asks no questions either: ' + JSON.stringify(strip));
  // Reading help says "another device", never "a phone", for one let in (the house rule)
  await p.goto(base + '/settings/reading-help/');
  await until(async () => /has been let in/.test(await p.locator('main').innerText()), 'Reading help draws its band');
  const band = await p.locator('main').innerText();
  assert(/Another device that has been let in/.test(band) && !/phone/i.test(band), 'Reading help says another device, not a phone');
  await p.goto(base + '/settings/devices/');
  await p.waitForSelector('main[data-loaded]');
  eq(await p.locator('[data-name]').inputValue() !== '', true, 'this computer has a name in the box');
  has(await p.locator('[data-partner="p-laptop"]').textContent(), 'laptop', 'the partner is listed');
  assert(/does not answer now|not tried yet/.test(await p.locator('[data-partner="p-laptop"]').textContent()), 'with whether it answers');
  has(await p.locator('[data-partner="p-laptop"]').textContent(), 'not synced yet', 'and that it has not synced yet');
  eq(await p.locator('[data-questions]').count(), 0, 'no questions');
  eq(await p.locator('li[data-settled]').count(), 3, 'three lines of what sync settled');
  has(await p.locator('li[data-settled="s1"]').textContent(), 'The change on laptop is newer, so it replaced this computer’s, which is kept for a day and as a diff file.', 'the newer one won');
  assert(/^(today|yesterday) \d\d:\d\d$/.test((await p.locator('li[data-settled="s1"] .what small').textContent()).trim()), 'with its time, short: today hh:mm');
  has(await p.locator('li[data-settled="s2"]').textContent(), 'Demo book came back: it was deleted here and changed on laptop', 'a thing came back');
  has(await p.locator('li[data-settled="s3"]').textContent(), 'The change on this computer is newer, so it won; laptop keeps its older version for a day.', 'and this computer’s won');
  // UX review 13: the list is of paired devices, each row saying what it is; pairing names both kinds; the diffs
  // say what they hold in the learner's words
  eq(await p.locator('#partners h2').textContent(), 'Paired devices', 'the list is “Paired devices”');
  eq(await p.locator('[data-partner="p-laptop"]').getAttribute('data-kind'), 'computer', 'the laptop is a computer');
  assert((await p.locator('[data-partner="p-laptop"] .what small').textContent()).startsWith('a computer · '), 'and its row says so');
  eq(await p.locator('[data-partner="p-phone"]').getAttribute('data-kind'), 'device', 'a partner that only calls is a device');
  assert((await p.locator('[data-partner="p-phone"] .what small').textContent()).startsWith('a device · '), 'and its row says so');
  eq(await p.locator('#pair h2').textContent(), 'Pair a computer or a device', 'pairing names both kinds');
  has(await p.locator('#diffs .why').textContent(), 'The lines a newer version replaced.', 'the diff files say what they are');
  assert(!/git/.test(await p.locator('main').innerText()), 'and git is not named on the page');
  eq(await p.locator('[data-switch="send"]').isChecked(), false, 'send is off');
  eq(await p.locator('[data-switch="accept"]').isChecked(), false, 'accept is off');
  has(await p.locator('[data-cap]').textContent(), 'Whisper, LaTeX', 'what this computer can run');
  eq(await p.locator('[data-jobs] [data-job]').count(), 2, 'the jobs are listed');
  // a0.7.2 review: this computer pulling from the laptop while the laptop pulls from it -- both meters, each its way
  await Deno.writeTextFile(work + '/both-ways', 'yes');
  const laptop = p.locator('[data-partner="p-laptop"]');
  await until(async () => await laptop.locator('[data-sync-progress]:visible').count() === 2, 'both directions are drawn', 10000);
  has(await laptop.locator('[data-sync-progress="receiving"]').innerText(), 'Receiving The book coming in', 'the pull from it');
  has(await laptop.locator('[data-sync-progress="sending"]').innerText(), 'Sending The book going out', 'and its pull from here');
  await Deno.remove(work + '/both-ways');
  await until(async () => await laptop.locator('[data-sync-progress] progress:visible').count() === 0, 'both meters end', 10000);
  eq(await p.locator('[data-kept="k1"]').count(), 1, 'a version kept for a day');
  eq(await p.locator('[data-diffs] [data-diff]').count(), 2, 'the diff files');
  assert(await p.locator('[data-ood-section]').isVisible(), 'the out-of-date build is listed');
  eq(await p.locator('[data-hold-lang]').count() > 5, true, 'every language can be left out');
  eq(await p.locator('.sdoor.on').getAttribute('href'), '/settings/devices/', 'the door row marks Devices');
  has(await p.locator('.foot').textContent(), 'sync is not a backup', 'the foot says sync is not a backup');
  eq(await p.locator('.foot a').getAttribute('href'), '/guide/site/getting-started/several-computers.html', 'and links the guide page');

  // b) pairing
  await p.click('[data-pair-start]');
  await p.waitForSelector('[data-offer] [data-code]');
  assert(/^[A-Z0-9]{3}-[A-Z0-9]{3,4}$/.test((await p.locator('[data-offer] [data-code]').textContent()).trim()), 'a code is shown');
  assert(await p.locator('[data-offer] .qr svg path').count() === 1, 'with its QR code');
  assert(await p.locator('[data-offer] li.addr').count() >= 1, 'and the addresses to type with it');
  await p.click('[data-pair-stop]');
  await until(async () => (await api('state')).pairing === 0, 'the code was thrown away');
  assert(true, 'throwing the code away is a button');

  // c) no banner, and the mark
  await p.goto(base + `/studio/doc/${seeded.doc}`);
  await p.waitForSelector('[data-sync-ood]');
  has(await p.locator('[data-sync-ood]').textContent(), 'Out of date', 'the PDF is marked out of date');
  eq(await p.locator('[data-sync-ood] button[data-sync-rebuild]').textContent(), 'Build again', 'with the page’s own build behind a button');
  eq(await p.locator('[data-sync-banner]').count(), 0, 'no question banner on a document');
  // nor anywhere: no script of the pages draws a question banner any more (sync asks no questions, a0.8.0), which a
  // book's page, read after a wait, could only show by a count of nothing -- so the scripts are read instead
  const banners = [];
  for (const dir of ['lib', 'markdown/app/static', 'markdown/app/templates', 'youtube/lib']) {
    for await (const f of Deno.readDir(root + '/' + dir)) {
      if (!f.isFile || !/\.(js|html|py)$/.test(f.name)) continue;
      if (/data-sync-banner/.test(await Deno.readTextFile(root + '/' + dir + '/' + f.name))) banners.push(dir + '/' + f.name);
    }
  }
  eq(banners, [], 'nor on a book or any page: no script draws a question banner (data-sync-banner)');

  // i) phone width: the door, the settled lines, the delete box
  const phone = await browser.newContext({viewport: {width: 390, height: 800}, isMobile: true, hasTouch: true});
  const m = await phone.newPage();
  m.on('pageerror', e => errors.push(e.message));
  await m.goto(base + '/settings/devices/');
  await m.waitForSelector('main[data-loaded]');
  await m.waitForSelector('li[data-settled="s1"]');
  eq(await m.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), true, 'the door fits 390 px');
  const sb = await m.locator('[data-settled-drop="s1"]').boundingBox();
  assert(sb.x >= 0 && sb.x + sb.width <= 390, 'a settled line’s button is whole on the screen');
  await m.goto(base + '/studio/');
  await m.waitForSelector(`[data-id="${seeded.doc}"] .card-del, .card-del`);
  await m.locator('.card-del').first().tap();
  await m.waitForSelector('[data-sync-delete] [data-box="everywhere"]');
  const dialogBox = await m.locator('[data-sync-delete] [role=dialog]').boundingBox();
  for (const v of ['everywhere', 'here', 'cancel']) {
    const bx = await m.locator(`[data-sync-delete] [data-box="${v}"]`).boundingBox();
    assert(bx.x >= 0 && bx.x + bx.width <= 390 && bx.height >= 44, `the delete box’s “${v}” button is whole at 390 px`);
    // UX review 16: full width on a phone (the dialog's width less its padding)
    assert(bx.width >= dialogBox.width - 40, `and as wide as the box: ${Math.round(bx.width)} of ${Math.round(dialogBox.width)}`);
  }
  eq(await m.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), true, 'the delete box fits 390 px');
  await m.locator('[data-sync-delete] [data-box="cancel"]').tap();
  await phone.close();

  // d) settled by sync
  await p.goto(base + '/settings/devices/');
  await p.waitForSelector('li[data-settled="s1"]');
  const dlink = await p.locator('[data-settled-diff]').getAttribute('href');
  const dtext = await (await fetch(base + dlink)).text();
  has(dtext, '+The bell rang once.', 'the line’s diff is the version it replaced');
  eq(await p.locator('li[data-settled="s2"] [data-settled-put-back]').count(), 0, 'nothing to put back where the thing came back');
  await p.click('[data-settled-put-back="k2"]');
  await until(async () => !(await api('overview')).kept.some(k => k.id === 'k2'), 'put back from its line');
  assert(true, 'the version a newer one replaced is put back from its line');
  await p.click('[data-settled-drop="s3"]');
  await until(async () => !(await api('overview')).settled.some(e => e.id === 's3'), 'dismissed');
  assert(true, 'a line is dismissed');
  await p.goto(base + '/settings/devices/question/q1');
  has(await p.locator('main').textContent(), 'no more questions', 'an old question’s link says there are none');

  // e) the delete box on the studio's library
  await p.goto(base + '/studio/');
  await p.waitForSelector('.card-del');
  await p.locator('.card-del').first().click();
  await p.waitForSelector('[data-sync-delete]');
  has(await p.locator('[data-sync-delete] [data-box="everywhere"]').textContent(), 'Delete on every device', 'delete on every device');
  has(await p.locator('[data-sync-delete] [data-box="here"]').textContent(), 'Remove from this device only', 'or on this one only');
  eq(await p.locator('[data-sync-delete] [data-box="here"]').isDisabled(), true, 'which cannot be done here');
  has(await p.locator('[data-sync-delete] [data-box-note="here"]').textContent(), 'Not possible here: ', 'and the box says why, in words');
  // UX review 16: each explanation is under its own button, and the keyboard starts on Cancel, never on a deletion
  has(await p.locator('[data-sync-delete] [data-box-note="everywhere"]').textContent(), 'It goes to the trash here. On the other devices it is deleted at the next sync, and kept there for a day.', 'what “every device” does is said with it');
  for (const v of ['everywhere', 'here']) {
    const b = await p.locator(`[data-sync-delete] [data-box="${v}"]`).boundingBox();
    const n = await p.locator(`[data-sync-delete] [data-box-note="${v}"]`).boundingBox();
    assert(n.y >= b.y + b.height - 1 && n.y - (b.y + b.height) < 12 && Math.abs(n.x - b.x) < 2, `the note of “${v}” sits right under its button`);
  }
  eq(await p.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-box')), 'cancel', 'the focus is on Cancel');
  await p.keyboard.press('Enter');
  eq(await p.locator('[data-sync-delete]').count(), 0, 'Enter at once is Cancel: it closes the box');
  eq((await api('unit', {unit: seeded.doc_uid})).unit, seeded.doc_uid, 'and deletes nothing');
  await p.locator('.card-del').first().click();
  await p.waitForSelector('[data-sync-delete]');
  await p.click('[data-sync-delete] [data-box="cancel"]');
  eq(await p.locator('[data-sync-delete]').count(), 0, 'Cancel closes it');
  eq((await api('unit', {unit: seeded.doc_uid})).unit, seeded.doc_uid, 'and deletes nothing');

  // f) a switch, a job, a version put back, a diff deleted
  await p.goto(base + '/settings/devices/');
  await p.waitForSelector('main[data-loaded]');
  await p.check('[data-switch="send"]');
  await until(async () => (await api('overview')).switches.send === true, 'send turned on from the page');
  assert(true, 'a job switch is set from the page');
  await p.click('[data-cancel="j1"]');
  await until(async () => (await api('overview')).jobs.find(j => j.id === 'j1').state === 'cancelled', 'job cancelled');
  assert(true, 'a job is cancelled from the page');
  await p.click('[data-put-back="k1"]');
  await until(async () => !(await api('overview')).kept.some(k => k.id === 'k1'), 'put back');
  assert(true, 'a version kept for a day is put back from the page');
  const before = (await api('overview')).diffs.length;
  const first = await p.locator('[data-diffs] [data-diff]').first().getAttribute('data-diff');
  const body = await (await fetch(base + '/settings/devices/diff/' + first)).text();
  assert(body.length > 0, 'a diff file can be read');
  await p.click(`[data-diff-delete="${first}"]`);
  await until(async () => (await api('overview')).diffs.length === before - 1, 'diff deleted');
  assert(true, 'a diff file is deleted from the page');

  // g) leases
  const doc = {unit: seeded.doc_uid};
  eq((await api('unit', doc)).editing, 0, 'nobody edits the document');
  const ed = await ctx.newPage();
  if (Deno.env.get('DEBUG')) {
    ed.on('request', r => { if (r.url().includes('lease')) console.log('   req', r.method(), r.url()); });
    ed.on('dialog', d => console.log('   dialog', d.type()));
    ed.on('console', m => console.log('   console', m.text()));
  }
  await ed.goto(base + `/studio/doc/${seeded.doc}/edit`);
  await ed.waitForSelector('[data-sync-other]');
  // UX review 16: when and where it changed, the partner's name set apart, the "kept for a day" said in this case
  // too, a look at the difference, and the focus on the choice that changes nothing
  const lead = (await ed.locator('[data-sync-other] [role=dialog] p').first().textContent()).trim();
  assert(/^A newer version of this document is on laptop: changed there (today|yesterday) \d\d:\d\d\.$/.test(lead), 'the editor says where and when it changed: ' + lead);
  eq(await ed.locator('[data-sync-other] [role=dialog] p').first().locator('b').textContent(), 'laptop', 'the partner’s name set apart');
  has(await ed.locator('[data-sync-other] [data-box="take"]').textContent(), 'Take laptop’s version', 'take it');
  has(await ed.locator('[data-sync-other] [data-box-note="take"]').textContent(), 'this computer’s is kept for a day', 'saying the version here is kept for a day');
  has(await ed.locator('[data-sync-other] [data-box="keep"]').textContent(), 'Keep editing this one', 'or keep editing this one');
  eq(await ed.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-box')), 'keep', 'the focus is on “Keep editing this one”');
  await ed.click('[data-sync-other] [data-box="look"]');
  await ed.waitForSelector('[data-sync-other] [data-box-diff]');
  const look = await ed.locator('[data-sync-other] [data-box-diff]').textContent();
  assert(look.includes('\n-The bell rang twice.\n') && look.includes('\n+The bell rang once.\n'), 'Look at the difference shows the lines a take replaces and brings: ' + JSON.stringify(look));
  eq(await ed.locator('[data-sync-other] [data-box-diff] .del').textContent(), '-The bell rang twice.\n', 'the line replaced is marked');
  eq(await ed.locator('[data-sync-other]').count(), 1, 'and the box stays open');
  eq((await api('unit', doc)).editing, 0, 'nothing held while it asks');
  await ed.click('[data-sync-other] [data-box="keep"]');
  await until(async () => (await api('unit', doc)).editing === 1, 'the editor took its lease');
  assert(true, 'the studio editor holds its document while open');
  await until(() => ed.evaluate(() => !document.getElementById('src').readOnly), 'the editor is open to typing', 10000);
  assert(true, 'and is open to typing once it holds it');
  await ed.goto(base + '/settings/');
  if (Deno.env.get('DEBUG')) console.log('   ed now at', ed.url(), await ed.evaluate(() => typeof window.ParsehLease));
  await until(async () => (await api('unit', doc)).editing === 0, 'the editor let go');
  assert(true, 'and lets go when it is left');
  await ed.close();
  await Deno.writeTextFile(work + '/hold-write', '1');
  await until(async () => !!(await Deno.stat(work + '/hold-write.held').catch(() => null)), 'the sync holds the document', 10000);
  const ed2 = await ctx.newPage();
  await ed2.goto(base + `/studio/doc/${seeded.doc}/edit`);
  await ed2.click('[data-sync-other] [data-box="keep"]');
  await ed2.waitForSelector('[data-sync-busy]');
  has(await ed2.locator('[data-sync-busy]').textContent(), 'Sync is writing this', 'while a sync writes, the editor says so');
  eq(await ed2.locator('#src').evaluate(e => e.readOnly), true, 'and its text cannot be typed in');
  await Deno.remove(work + '/hold-write');
  await until(async () => await ed2.locator('[data-sync-busy]').count() === 0, 'the note goes', 10000);
  eq(await ed2.locator('#src').evaluate(e => e.readOnly), false, 'it opens by itself a moment later');
  eq((await api('unit', doc)).editing, 1, 'holding the document now');
  await ed2.goto(base + '/settings/');
  await until(async () => (await api('unit', doc)).editing === 0, 'the second editor let go');
  await ed2.close();
  // the box in the dark theme reads (it took a white ground under the page's light ink before: the studio names
  // no --bg); every text of it at least 4.5:1 on its ground
  const dark = await browser.newContext({viewport: {width: 390, height: 844}, colorScheme: 'dark', isMobile: true, hasTouch: true});
  await dark.addInitScript(() => { try { localStorage.setItem('parseh_theme', 'dark'); } catch (e) {} });
  const dk = await dark.newPage();
  await dk.goto(base + `/studio/doc/${seeded.doc}/edit`);
  await dk.waitForSelector('[data-sync-other]');
  const ratios = await dk.evaluate(() => {
    const rgb = c => (/(\d+)\D+(\d+)\D+(\d+)/.exec(c) || []).slice(1).map(Number);
    const lum = c => { const v = rgb(c).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); });
                       return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
    const box = document.querySelector('[data-sync-other] [role=dialog]'), ground = getComputedStyle(box).backgroundColor;
    return [Math.round(lum(ground) * 100) / 100, ...[...box.querySelectorAll('p, small, button')].map(e => {
      const own = getComputedStyle(e).backgroundColor, bg = /rgba\(.*, 0\)|transparent/.test(own) ? ground : own;
      return [e.textContent.trim().slice(0, 30), Math.round(ratio(getComputedStyle(e).color, bg) * 10) / 10];
    })];
  });
  const groundLum = ratios.shift();
  assert(groundLum < 0.2, 'the box is on a dark ground in the dark theme: ' + groundLum);
  assert(ratios.length >= 7 && ratios.every(([, r]) => r >= 4.5), 'the editor’s box reads in the dark theme: ' + JSON.stringify(ratios));
  await dark.close();
  const deckUnit = {unit: 'deck:' + seeded.deck};
  await p.goto(base + `/exercises/deck/${seeded.deck}/`);
  await p.click('#btn-options');
  await until(async () => (await api('unit', deckUnit)).editing === 1, 'the deck options hold the deck');
  assert(true, 'a deck’s options hold the deck while open');
  await p.waitForSelector('.dk-options-modal');
  assert(true, 'the options open once the deck is held');
  await p.keyboard.press('Escape');
  await until(async () => await p.locator('.dk-options-modal').count() === 0, 'the options closed');
  await until(async () => (await api('unit', deckUnit)).editing === 0, 'and let go when closed');
  assert(true, 'and let go when closed');

  // h) make identical
  await p.goto(base + '/settings/devices/');
  await p.waitForSelector('main[data-loaded]');
  await p.click('[data-identical-ask="p-laptop"]');
  await p.waitForSelector('[data-summary="p-laptop"]');
  const sum = await p.locator('[data-summary]').textContent();
  has(sum, '4 replaced, 2 added, 1 deleted', 'the summary first: how many replaced, added, deleted');
  has(await p.locator('[data-lost]').textContent(), 'The bell', 'the changes that will be lost');
  has(sum, 'Transcribe the interview', 'the jobs cancelled');
  has(sum, 'is not changed', 'and that the partner is not changed');
  await p.click('[data-identical-go="p-laptop"]');
  await until(async () => (await p.locator('[data-identical]').textContent()).includes('now identical'), 'made identical');
  assert(await p.locator('[data-identical] a[download]').count() === 1, 'the lost changes are offered as a diff');

  // j) lane H
  await p.goto(base + '/settings/devices/');
  await p.waitForSelector('main[data-loaded]');
  assert(await p.locator('[data-copied]').isVisible(), 'an identity made on another machine is told');
  has(await p.locator('[data-copied]').textContent(), 'made on oldbox', 'naming the machine it was made on');
  eq(await p.locator('[data-copied] [data-copied-new]').count(), 1, 'offering a new identity');
  eq(await p.locator('[data-copied] [data-same-computer]').count(), 1, 'or "it is the same computer"');
  has(await p.locator('[data-partner="p-laptop"]').textContent(), 'holds little', 'a partner that holds little says so');
  // a0.7.1 (1D): a device that only calls and has not called lately is "away", in those words
  const callsOnly = p.locator('[data-partner="p-phone"]');
  has(await callsOnly.textContent(), 'away: it last called', 'a partner that only calls, silent, is away');
  has(await callsOnly.textContent(), 'it only calls: it syncs when it calls this computer', 'and says why');
  assert(!/does not answer|not tried yet/.test(await callsOnly.textContent()), 'never "does not answer"');
  eq(await callsOnly.locator('[data-sync]').count(), 0, 'no sync button: nothing here calls it');
  eq(await callsOnly.locator('[data-identical-ask]').count(), 0, 'nor "make identical"');
  eq(await callsOnly.locator('[data-remove="p-phone"]').count(), 1, 'it can be removed');
  const gone = await api('remove', {id: 'p-phone'});
  eq([gone.removed, gone.told], [true, false], 'removed here, never called to be told');
  has(gone.why, 'it learns it at its next call', 'saying when it learns it');
  await p.goto(base + '/settings/devices/');
  await p.waitForSelector('main[data-loaded]');
  const desk = p.locator('[data-partner="p-desk"]');
  has(await desk.textContent(), 'desk removed this computer on', 'a partner that removed this computer says so');
  eq(await desk.locator('[data-remove-too="p-desk"]').count(), 1, 'with a button to remove it here too');
  eq(await desk.locator('[data-sync]').count(), 0, 'and no sync button: it would be refused');
  assert(await p.locator('[data-new-identity-confirm]').isHidden(), 'the confirmation waits for the button');
  await p.click('[data-new-identity]');
  const conf = p.locator('[data-new-identity-confirm]');
  assert(await conf.isVisible(), 'the new identity is asked first');
  has(await conf.textContent(), 'a new install id and a new key', 'saying what changes');
  has(await conf.textContent(), 'The list of partners is emptied', 'that the partners are emptied');
  has(await conf.textContent(), 'They are not told anything', 'and why they are not told');
  await p.click('[data-new-identity-cancel]');
  assert(await conf.isHidden(), 'cancel takes it away, nothing changed');
  eq((await api('state')).this.install, '0123456789abcdef'.repeat(2), 'the identity is the same');

  // k) lane I: the third Network door, Paired computers -- shut, so the
  //    Devices page says sync from the partners is paused, with a link; opened on Network, at 1280 and at 390 px
  {
    // b) showed a code, which opened the door: it is shut again on Network's own route, as its switch does
    eq((await api('state')).door, true, 'showing a code earlier opened the door');
    const shut = await (await fetch(base + '/settings/api/network', {method: 'POST',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify({paired: false})})).json();
    eq(shut.ok, true, 'the door shut on Network');
    await p.reload();
    await p.waitForSelector('main[data-loaded]');
    const note = p.locator('[data-door-shut]');
    assert(await note.isVisible(), 'Devices: the door shut with partners -> the paused note shows');
    has(await note.textContent(), 'Sync from your partners is paused', 'saying sync is paused');
    eq(await note.locator('a[href="/settings/network/"]').count(), 1, 'with a link to Network');
    eq((await api('state')).door, false, 'the state says the door is shut');
    const net = await ctx.newPage();
    net.on('pageerror', e => errors.push(e.message));
    await net.goto(base + '/settings/network/');
    const sw = net.locator('[data-door="paired"]');
    eq(await sw.count(), 1, 'Network has a third switch, Paired computers');
    eq(await sw.isChecked(), false, 'drawn shut');
    const lab = net.locator('label.door', {has: sw});
    has(await lab.textContent(), 'Paired computers', 'named');
    has(await lab.textContent(), 'never a browser', 'saying it lets in no browser');
    has(await lab.textContent(), 'computers are paired with this one', 'and who is behind it');
    eq(await net.locator('label.door:has([data-door])').count(), 3, 'three doors, in the style of the other two');  // (a0.7.5: the mobile-data switch below wears their style and is no door)
    await sw.check();
    await net.click('[data-save]');
    await until(async () => (await net.locator('[data-doing]').textContent()).startsWith('Saved'), 'saved');
    eq((await api('state')).door, true, 'the door is open after the save');
    await p.reload();
    await p.waitForSelector('main[data-loaded]');
    assert(await p.locator('[data-door-shut]').isHidden(), 'Devices: the paused note is gone with the door open');
    await net.close();
    const phone3 = await browser.newContext({viewport: {width: 390, height: 800}, isMobile: true, hasTouch: true});
    const m = await phone3.newPage();
    await m.goto(base + '/settings/network/');
    eq(await m.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), true,
       'Network with three doors fits 390 px');
    const bb = await m.locator('label.door', {has: m.locator('[data-door="paired"]')}).boundingBox();
    assert(bb && bb.x >= 0 && bb.x + bb.width <= 390, 'the third door is whole on a 390 px screen');
    eq(await m.locator('[data-door="paired"]').isChecked(), true, 'and shown open there');
    await phone3.close();
  }
  {
    const phone2 = await browser.newContext({viewport: {width: 390, height: 800}, isMobile: true, hasTouch: true});
    const m = await phone2.newPage();
    await m.goto(base + '/settings/devices/');
    await m.waitForSelector('main[data-loaded]');
    await m.click('[data-copied-new]');
    await m.waitForSelector('[data-new-identity-confirm]:not([hidden])');
    eq(await m.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), true,
       'the notice and the confirmation fit 390 px');
    for (const sel of ['[data-new-identity-go]', '[data-new-identity-cancel]', '[data-same-computer]', '[data-remove-too="p-desk"]']) {
      const bb = await m.locator(sel).boundingBox();
      assert(bb && bb.x >= 0 && bb.x + bb.width <= 390, sel + ' is whole on a 390 px screen');
    }
    await phone2.close();
  }
  await desk.locator('[data-remove-too="p-desk"]').click();
  await until(async () => await p.locator('[data-partner="p-desk"]').count() === 0, 'desk removed here too');
  has(await p.locator('[data-say]').textContent(), 'desk was removed here too', 'and the page says so');
  await p.click('[data-same-computer]');
  await until(async () => await p.locator('[data-copied]').isHidden(), 'the notice goes');
  eq((await api('state')).this.copied, null, '"the same computer" is kept');
  await p.click('[data-new-identity]');
  await p.click('[data-new-identity-go]');
  await until(async () => (await p.locator('[data-say]').textContent()).includes('its own identity now'), 'a new identity');
  has(await p.locator('[data-say]').textContent(), 'the 1 partner was taken off the list', 'the partners emptied, said');
  const st = await api('state');
  assert(st.this.install !== '0123456789abcdef'.repeat(2) && /^[0-9a-f]{32}$/.test(st.this.install), 'a new install id');
  eq(st.partners, [], 'no partner left');
  await until(async () => (await p.locator('[data-partners]').textContent()).includes('Nothing is paired yet'), 'the page shows none');
  assert(true, 'the page shows none');

  // l) a DEVICE's Settings -> Your computers (the app mode, 390 x 844, touch), on a tree of its own: the lines of
  // Settled by sync in the computer's words with "this device", plain sentences with a short time, Put this
  // device's back where something was replaced, Dismiss, the first five and "Show all n"; the two boxes as on a
  // phone (a0.8.0 UX review 12, 16)
  {
    const KEY = 'k'.repeat(43);
    appWork = await Deno.makeTempDir({prefix: 'parseh-devices-app-'});
    const aport = 20000 + Math.floor(Math.random() * 20000);
    const abase = `http://127.0.0.1:${aport}`;
    appProc = new Deno.Command(python, {args: [root + '/tests/devices_harness.py', 'serve', appWork, String(aport)], cwd: root,
      env: {PARSEH_APP: 'android', PARSEH_APP_KEY: KEY, DEVICES_SETTLED_MORE: '4'}, stdin: 'null', stdout: 'piped', stderr: 'piped'}).spawn();
    const alog = [];
    for (const st of [appProc.stdout, appProc.stderr]) (async () => {
      const r = st.pipeThrough(new TextDecoderStream()).getReader();
      for (;;) { const {value, done} = await r.read(); if (done) break; alog.push(value); }
    })();
    const aseed = await until(() => { const l = alog.join('').split('\n').find(x => x.startsWith('SEEDED ')); return l && JSON.parse(l.slice(7)); },
                              'the app tree is seeded', 60000);
    const aapi = async (route, body) => (await fetch(abase + '/settings/api/devices/' + route, {method: 'POST',
      headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + KEY}, body: JSON.stringify(body || {})})).json();
    await until(async () => (await aapi('state')).this, 'the device answers', 60000);
    const actx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true});
    await actx.addCookies([{name: 'parseh_app_key', value: KEY, url: abase}, {name: 'parseh_mode', value: 'mobile', url: abase}]);
    const a = await actx.newPage();
    a.on('pageerror', e => errors.push('app: ' + e.message));
    await a.goto(abase + '/m/settings/devices/');
    await a.waitForSelector('#as-devices [data-settled-card] li[data-settled]', {timeout: 20000});
    const card = a.locator('#as-devices [data-settled-card]');
    has(await card.locator('h3').textContent(), 'Settled by sync · 7', 'the device’s card counts every line');
    eq(await card.locator('li[data-settled]').count(), 5, 'and shows the first five');
    eq(await card.locator('[data-settled-all]').textContent(), 'Show all 7', 'with “Show all 7”');
    const s1 = card.locator('li[data-settled="s1"]');
    eq((await s1.locator('.as-settled-line').textContent()), 'The bell was changed here and on laptop. The change on laptop is newer, so it replaced this device’s, which is kept for a day.',
       'the computer’s words, with “this device” (no diff file named: a device reads none)');
    eq(await s1.locator('.as-settled-line').evaluate(e => getComputedStyle(e).fontWeight), '400', 'a plain sentence, never set in bold');
    assert(/^(today|yesterday) \d\d:\d\d$/.test((await s1.locator('[data-settled-at]').textContent()).trim()), 'with its time, short');
    eq(await card.locator('li[data-settled="s2"] [data-settled-put-back]').count(), 0, 'nothing to put back where a thing came back');
    await card.locator('[data-settled-all]').tap();
    await until(async () => await card.locator('li[data-settled]').count() === 7, 'Show all draws every line');
    assert(true, '“Show all 7” draws the seven');
    await s1.locator('[data-settled-put-back="k2"]').tap();
    await until(async () => !(await aapi('overview')).kept.some(k => k.id === 'k2'), 'put back on the device');
    assert(true, 'Put this device’s back, from its line on the device');
    await card.locator('[data-settled-drop="s3"]').tap();
    await until(async () => !(await aapi('overview')).settled.some(e => e.id === 's3'), 'dismissed on the device');
    assert(true, 'a line is dismissed on the device');
    eq(await a.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true, 'no sideways scroll');
    // the boxes in the app mode
    a.evaluate(u => window.ParsehSync.askDelete({unit: u}, {title: 'The bell'}), aseed.doc_uid).catch(() => {});
    await a.waitForSelector('[data-sync-delete] [data-box="cancel"]');
    eq(await a.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-box')), 'cancel', 'the device’s delete box starts on Cancel');
    const dbox = await a.locator('[data-sync-delete] [role=dialog]').boundingBox();
    const ev = await a.locator('[data-sync-delete] [data-box="everywhere"]').boundingBox();
    assert(ev.width >= dbox.width - 40, 'its buttons are as wide as the box on a device');
    await a.locator('[data-sync-delete] [data-box="cancel"]').tap();
    a.evaluate(u => window.ParsehSync.otherVersion({unit: u}), aseed.doc_uid).catch(() => {});
    await a.waitForSelector('[data-sync-other] [data-box-note="take"]');
    has(await a.locator('[data-sync-other] [data-box-note="take"]').textContent(), 'this device’s is kept for a day (Settings → Your computers can put it back)',
        'the editor’s box on a device names the device and where to put it back');
    await a.locator('[data-sync-other] [data-box="keep"]').tap();
    await actx.close();
  }

  eq(errors, [], 'no page threw');
} finally {
  await browser.close();
  for (const [pr, w] of [[proc, work], [appProc, appWork]]) {
    if (!pr) continue;
    try { pr.kill('SIGTERM'); } catch (_) {}
    await pr.status;
    if (w) await Deno.remove(w, {recursive: true}).catch(() => {});
  }
}
console.log(`devices_page: ${passed} checks passed` + (failed.length ? `, ${failed.length} FAILED` : ''));
if (failed.length) Deno.exit(1);
