// SPDX-License-Identifier: GPL-3.0-or-later
/* A VIDEO'S LANGUAGE, CHANGED AND SYNCED (a0.7.3, P2.4; the owner's point 9), on the launcher's device PAIRED WITH A
   REAL PARTNER (a computer, tests/app_device.py partner), by touch, under the device's limits:

     * the partner holds a Persian video filed under English, with a film of 2 MB; the device syncs and holds it
       (without its film, as a device does);
     * on the device, the player's ⚙ -> This video -> Language: English — change… -> Persian -> Move it to Persian:
       the device's folder is videos/persian/<id>/ now;
     * Sync now: the computer has moved its own copy -- videos/persian/<id>/, video.json "fa", the film where it was
       (the same bytes), nothing under videos/english/ -- and the device's send carried no film and asked nothing:
       no question on either side, the computer's summary says it MOVED the video;
     * on the computer (its door, the one its video info sheet uses: tests/video_language.mjs drives that page),
       Persian -> Arabic; Sync now: the device renamed its copy, still without its film (its record moved with it),
       its videos shelf shows the video under Arabic, and nothing was asked;
     * the hashes agree on both sides at the end.

     CHROME_BIN=… PARSEH_PYTHON=… flock ~/.cache/parseh-suite.lock deno run --allow-all tests/app_video_language.mjs */
import { startDevice, PY, settle } from './lib/applaunch.mjs';
import { check, until, failed, sleep, done } from './lib/check.mjs';

// the suite's checks are soft (a failure is listed, the suite goes on): the toolbox's check, and an eq made of it
const eqSoft = (got, want, m) => check(JSON.stringify(got) === JSON.stringify(want), m, {got, want});
const dec = new TextDecoder();
function pyRun(code, ...args) {
  const o = new Deno.Command(PY, {args: ['-c', code, ...args]}).outputSync();
  if (!o.success) throw Error('python: ' + dec.decode(o.stderr));
  return JSON.parse(dec.decode(o.stdout));
}
const SQL = 'import json,sqlite3,sys\nc=sqlite3.connect(sys.argv[1])\nprint(json.dumps(c.execute(sys.argv[2]).fetchall()))';
const sql = (db, q) => pyRun(SQL, db, q);
const exists = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };

const VID = 'fArLang0001';
const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true});
const D = dev.run + '/device/root', Pt = dev.run + '/partner/root';
try {
  console.log('\n== the computer holds a Persian video filed under English; the device syncs');
  pyRun(`import json, sys, wave
d = sys.argv[1] + '/youtube/videos/english/${VID}'
import os; os.makedirs(d)
segs = [{'start': 0, 'text': 'سلام، امروز می‌خواهیم', 'chunks': [{'fa': 'سلام،', 'en': 'hello'}, {'fa': 'امروز می‌خواهیم', 'en': 'today we want'}]},
        {'start': 5, 'text': 'این یک ویدیوی کوتاه است', 'chunks': [{'fa': 'این یک ویدیوی کوتاه است', 'en': 'this is a short video'}]}]
json.dump({'id': '${VID}', 'url': '', 'title': 'Far language', 'channel': 'Far channel', 'language': 'en', 'gloss': 'en',
           'level': 'beginner', 'added': '2026-11-30', 'kind': 'audio'}, open(d + '/video.json', 'w'), ensure_ascii=False, indent=2)
json.dump({'segments': segs}, open(d + '/annotations.json', 'w'), ensure_ascii=False, indent=2)
open(d + '/transcript.txt', 'w').write('0:00\\nسلام، امروز می‌خواهیم\\n0:05\\nاین یک ویدیوی کوتاه است\\n')
w = wave.open(d + '/media.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes(bytes(range(256)) * 8192); w.close()
print('1')`, Pt);
  const FILM = Deno.statSync(Pt + '/youtube/videos/english/' + VID + '/media.wav').size;
  eqSoft((await dev.pair()).status, 200, 'paired with the real partner');
  const pid = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].id;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return await until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 'the sync with the computer to end, idle', {ms: 120000, every: 700});
  }
  // a0.8.0: sync asks no questions; what it settled by itself is listed instead, and a move settles nothing: on each
  // side no "questions" in the overview, no case pending, and no line settled
  const asked = b => ({questions: 'questions' in (b || {}), pending: ((b || {}).status || {}).pending,
                       settled: (b || {}).settled || []});
  const questions = async () => ({device: asked((await dev.devicePost('/settings/api/devices/overview')).body),
                                  computer: asked((await dev.partnerPost('/settings/api/devices/overview')).body)});
  const NONE = {questions: false, pending: 0, settled: []};
  const s0 = await syncNow();
  check(s0 && s0.last && s0.last.complete, 'the device synced with the computer');
  check(exists(D + '/youtube/videos/english/' + VID + '/video.json'), 'the device holds the video, under English');

  console.log('\n== on the device: the player\'s ⚙ -> This video -> Language');
  const page = dev.page;
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await dev.open('/youtube/v/' + VID + '/');
  await settle(page, 1500);
  await until(() => page.evaluate(() => !!(window.ParsehGear && ParsehGear.mounted() && window.ParsehVidLang)), 'the player\'s ⚙ mounted, with the video-language door', {ms: 30000});
  async function tapEl(handleSel) {
    await page.evaluate(s => document.querySelector(s).scrollIntoView({block: 'center'}), handleSel);
    await sleep(200);
    const r = await page.evaluate(s => { const b = document.querySelector(s).getBoundingClientRect(); return {x: b.x + b.width / 2, y: b.y + b.height / 2}; }, handleSel);
    await page.touchscreen.tap(r.x, r.y);
  }
  await tapEl('[data-parseh-gear]');
  await until(() => page.evaluate(() => !!document.querySelector('.pg-panel .pg-irow[data-pg-index=thisvideo]')), 'the ⚙\'s "This video" row', {ms: 10000});
  check(/English/.test(await page.evaluate(() => document.querySelector('.pg-irow[data-pg-index=thisvideo]').textContent)),
         'the ⚙\'s index has "This video", saying English');
  await tapEl('.pg-irow[data-pg-index=thisvideo]');
  const row = await until(() => page.evaluate(() => { const b = [...document.querySelectorAll('.pg-panel [data-pg-row=language] button')].find(x => x.getClientRects().length);
    if (!b) return ''; b.setAttribute('data-test-lang', '1'); return b.textContent; }), 'the Language row of This video', {ms: 10000});
  check(/Language: English — change…/.test(row || ''), 'its row: "Language: English — change…"');
  await tapEl('[data-test-lang]');
  await until(() => page.evaluate(() => !!document.querySelector('[data-vl=change] #vl-to option')), 'the language door\'s choices', {ms: 20000});
  await page.selectOption('#vl-to', 'fa');
  const what = await until(() => page.evaluate(() => { const w = document.querySelector('[data-vl=change] .vl-what'); return w && /moves from/.test(w.textContent) && w.textContent; }), 'what the move will do, said', {ms: 20000});
  check(/It moves from the English videos to the Persian videos\./.test(what || '') && /Other devices that sync with this one move it too/.test(what || ''),
         'what will happen, said first: the move, and that the other devices move it too');
  await page.evaluate(() => { const b = [...document.querySelectorAll('[data-vl=change] button')].find(x => /^Move it to Persian/.test(x.textContent)); b.setAttribute('data-test-go', '1'); });
  await tapEl('[data-test-go]');
  check(await until(() => exists(D + '/youtube/videos/persian/' + VID + '/video.json'), 'the device\'s copy under videos/persian/', {ms: 20000}), 'the device moved it: videos/persian/');
  check(!exists(D + '/youtube/videos/english/' + VID), 'and not under videos/english/');

  console.log('\n== Sync now: the computer moves its own copy');
  const s1 = await syncNow();
  check(s1 && s1.sent && s1.sent.complete, 'the device\'s send completed');
  const theirs = (s1.sent || {}).theirs || {};
  // the move as the computer's own log keeps it (synclog.moved_in): a state, read whatever sync ran last (the status
  // shows only the LAST sync, and the move written here is a change that a sync of its own may follow)
  const movedOn = (rootDir, uid) => (sql(rootDir + '/../config/sync/log.sqlite', `SELECT moved_to FROM moves WHERE unit='${uid}'`)[0] || [null])[0];
  eqSoft(movedOn(Pt, 'video:english/' + VID), 'video:persian/' + VID, 'the computer MOVED it (its change log says so)');
  if ((theirs.moved || []).length) eqSoft(theirs.moved[0][1], 'video:persian/' + VID, 'and the send\'s summary, when it is that sync\'s, says the same');
  check(((s1.sent || {}).blobs || {}).bytes < FILM / 4, 'no film crossed: ' + JSON.stringify((s1.sent || {}).blobs));
  const pmeta = JSON.parse(Deno.readTextFileSync(Pt + '/youtube/videos/persian/' + VID + '/video.json'));
  check(pmeta.language === 'fa', 'the computer\'s video.json says "fa"');
  check(!exists(Pt + '/youtube/videos/english/' + VID), 'nothing left under the computer\'s videos/english/');
  eqSoft(Deno.statSync(Pt + '/youtube/videos/persian/' + VID + '/media.wav').size, FILM, 'the computer\'s film is where the video is, the same bytes');
  eqSoft(await questions(), {device: NONE, computer: NONE}, 'nothing asked on either side');

  console.log('\n== on the computer: Persian -> Arabic; the device follows');
  const ch = await dev.partnerPost('/youtube/api/language', {video: VID, to: 'ar'});
  check(ch.body && ch.body.ok, 'the computer moved it to Arabic: ' + JSON.stringify(ch.body).slice(0, 200));
  const s2 = await syncNow();
  eqSoft(movedOn(D, 'video:persian/' + VID), 'video:arabic/' + VID, 'the device MOVED its copy (its change log says so)');
  if (((s2.last || {}).moved || []).length) eqSoft(s2.last.moved[0][1], 'video:arabic/' + VID, 'and the pull\'s summary, when it is that sync\'s, says the same');
  check(exists(D + '/youtube/videos/arabic/' + VID + '/video.json') && !exists(D + '/youtube/videos/persian/' + VID), 'the device\'s copy is under videos/arabic/');
  check(!exists(D + '/youtube/videos/arabic/' + VID + '/media.wav'), 'still without its film (the device holds it light)');
  check(((s2.last || {}).blobs || {}).bytes < FILM / 4, 'and no film came');
  eqSoft(await questions(), {device: NONE, computer: NONE}, 'nothing asked on either side');
  await dev.open('/m/videos/');
  await settle(page, 1500);
  eqSoft(await page.evaluate(v => { const c = document.querySelector('[data-video="' + v + '"]'); return c ? c.getAttribute('data-lang') : ''; }, VID), 'ar',
     'the device\'s videos shelf shows it under Arabic');
  const hashOf = (rootDir, uid) => (sql(rootDir + '/../config/sync/log.sqlite', `SELECT hash FROM units WHERE unit='${uid}'`)[0] || [null])[0];
  eqSoft(hashOf(D, 'video:arabic/' + VID), hashOf(Pt, 'video:arabic/' + VID), 'the same hash on both sides');
  check(!errors.length, 'no page threw: ' + errors.join(' | '));
} catch (e) {
  failed(String(e && e.stack || e));
} finally {
  await dev.close();
}
done();
