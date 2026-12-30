// SPDX-License-Identifier: GPL-3.0-or-later
/* WHERE A HEAVY JOB RUNS, CHOSEN BEFORE THE PRESS AND SAID (a0.8.8; lib/jobplace.py, lib/jobs.js ParsehJobs.where,
   docs/sync.md "Where a job runs"), driven in Chromium between two REAL installs paired through the pages' own doors
   (tests/sync_harness.py): "Mac", which has a dictionary for the pair and sends, and "Linux box", which accepts jobs
   and has more parts for it.  Both gloss with the stand-in seam of tests/glossjob_harness.py.

     1. the Dictionary page offers both before the press, each with what it has and its time, this computer the
        start; sent to the Linux box, it says so while it runs and after, and the glosses arrive;
     2. the last choice is kept on this install; run here, it says "on this computer";
     3. the chosen computer silent (SIGSTOP): said, nothing chosen in its place; a job sent to it waits, says so, and
        is taken back by the person;
     4. "send" off: one line, "Runs on this computer", and one that a paired computer could, with the switch's link;
     5. the same choice in a book's reader, the Texts shelf and Add a book;
     6. (part `lost`) a gloss, a translation and a count followed to their end though one answer is lost on the way
        (tests/lib/lostanswer.mjs): the Dictionary, the Texts shelf, Settings -> Reading help.
   SHOTS=<dir>: screenshots, light and dark, a computer's width and a phone's.

   WHERE_PART=dictionary|reader|player|texts|add|lost runs one part (each its own two installs, so they can run at once).

     CHROME_BIN=... PARSEH_PYTHON=... deno run --allow-all tests/where_pages.mjs */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startServer } from './lib/server.mjs';
import { check, done, eq, sleep, still, until } from './lib/check.mjs';
import { lose, named, WAYS } from './lib/lostanswer.mjs';

Deno.chdir(await Deno.realPath(new URL('..', import.meta.url)));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('SHOTS') || '';
const PARTS = ['dictionary', 'analyzer', 'corpus', 'translator', 'sentence'];
// the toolbox's wait, 15 s unless the place says otherwise; when it does not come, what the page says goes with the red.
// The times are a quiet machine's; two servers and a browser beside three other suites, their files on a disk, took
// four times as long (12-28: 60 s were not enough for an alignment that takes 5)
const SLOW = 4;
const pageSays = async () => await line() + ' | ' + flat(await page.locator('.pj-panel').innerText().catch(() => ''));
const seen = (fn, what, {ms = 15000, ...opts} = {}) => until(fn, what, {show: pageSays, ...opts, ms: ms * SLOW});
const FAKE = {deadline: 60, caps_ttl: 1, timeout: 3, gloss: 0.15};

async function py(...args) {
  const o = await new Deno.Command(PY, {args, stdout: 'null', stderr: 'piped'}).output();
  if (!o.success) throw Error(new TextDecoder().decode(o.stderr));
}
// (a sentence takes the stand-in 0.15 s; the two of a dictionary entry 0.6, long enough to be seen under way)
const PART = Deno.env.get('WHERE_PART') || '';
async function start(name, {env, ...fake}, shelf) {
  const srv = await startServer({harness: 'tests/sync_harness.py', args: ['serve', '{tree}', '{port}'],
    build: async tree => { await py('tests/dictdoor_harness.py', 'fixture', tree + '/dict');
      if (shelf) await shelf(tree);
      Deno.mkdirSync(tree + '/root', {recursive: true}); try { Deno.symlinkSync(Deno.cwd() + '/lib', tree + '/root/lib'); } catch (_) { /* there */ } },
    env: {SYNC_JOBS_FAKE: JSON.stringify({...FAKE, ...(shelf ? {} : {gloss: 0.6}), ...fake}), PARSEH_PARENT_PID: String(Deno.pid), ...env}});
  const inst = {name, srv, tree: srv.tree, base: `http://localhost:${srv.port}`};
  await seen(async () => { const r = await post(inst, '/settings/api/devices/state'); return r.status === 200 && r.j.this.key; },
              name + ' to answer with its key', {ms: 90000, every: 300});
  await post(inst, '/settings/api/devices/rename', {name});
  return inst;
}
async function post(inst, route, body) {
  const r = await fetch(inst.base + route, {method: 'POST', headers: {'Content-Type': 'application/json', Origin: inst.base},
                                             body: JSON.stringify(body || {})});
  return {status: r.status, j: await r.json().catch(() => ({}))};
}
const flat = s => String(s || '').replace(/\s+/g, ' ').trim();
const write = (p, t) => { Deno.mkdirSync(p.replace(/\/[^/]*$/, ''), {recursive: true}); Deno.writeTextFileSync(p, t); };
const switches = (inst, o) => write(`${inst.tree}/config/sync/jobs-switches.json`, JSON.stringify(o));

const entry = async (lang, q) => (await (await fetch(`${mac.base}/dictionary/api/search?lang=${lang}&q=${encodeURIComponent(q)}`)).json()).entries[0].id;
const errors = [];
let n = 0;
async function shoot(page, name) {
  if (!SHOTS) return;
  Deno.mkdirSync(SHOTS, {recursive: true});
  const was = page.viewportSize(), no = String(++n).padStart(2, '0');
  for (const [form, size] of [['computer', {width: 1280, height: 860}], ['narrow', {width: 390, height: 844}]]) {
    await page.setViewportSize(size);
    for (const theme of ['light', 'dark']) {
      await page.evaluate(t => document.documentElement.setAttribute('data-theme', t), theme);
      await sleep(80);
      await page.screenshot({path: `${SHOTS}/${no}-${name}--${form}-${theme}.png`});
    }
  }
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
  await page.setViewportSize(was);
}

let browser, mac, box, page, extra = null, narrated = false;
async function pair(shelf) {
  mac = await start('Mac', {caps: {gloss: {'it-en': ['dictionary'], 'fa-en': ['dictionary'], 'fa-it': ['dictionary']}, gloss_pace: {}, ...((extra || {}).mac || {})}, ...((extra || {}).fake || {})}, shelf);
  box = await start('Linux box', {caps: {gloss: {'it-en': PARTS, 'fa-en': PARTS, 'fa-it': PARTS}, gloss_pace: {'it-en': 0.9, 'fa-en': 0.9}, ...((extra || {}).box || {})}, ...((extra || {}).fake || {}), ...((extra || {}).boxFake || {})});
  const offer = (await post(box, '/settings/api/devices/pair-start')).j;
  const paired = await post(mac, '/settings/api/devices/pair-enter',
    {code: offer.said, address: `127.0.0.1:${box.srv.port}`, fingerprint: offer.fingerprint});
  check(paired.status === 200, 'the Mac is paired with the Linux box');
  switches(mac, {send: true});
  switches(box, {accept: true});
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  page = await browser.newPage({viewport: {width: 1280, height: 860}});
  page.setDefaultTimeout(12000 * SLOW);
  page.on('pageerror', e => errors.push(String(e)));
  page.on('requestfailed', r => { if (!/ERR_ABORTED/.test((r.failure() || {}).errorText || '')) errors.push('failed ' + r.url()); });      // aborted: a view replaced while it came
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 409 && !/(timings|waveform|mt\/synonyms\.en)\.json$/.test(r.url())) errors.push(r.status() + ' ' + r.url()); });
}

async function dictionaryPart() {
  const where = page.locator('[data-dd-where]');
  /* 1 ---- the owner's own case: the Dictionary page */
  const id = await entry('it', 'casa');
  await page.goto(`${mac.base}/dictionary/it/e/${encodeURIComponent(id)}`);
  await page.waitForSelector('[data-dd-where] input[type=radio]');
  const offered = flat(await where.innerText());
  console.log('  before the press:', offered);
  check(/This computer: Dictionaries · not timed yet on this computer/.test(offered), 'this computer, with what it has and that it was never timed');
  check(/Linux box: Dictionaries, Word analyzer, Translated sentences, Translator, Sentence model · less than a minute for these \d+ words/.test(offered),
        'the Linux box, with its parts by their cards\' names and its own measured time');
  check(await where.locator('input[value=here]').isChecked(), 'it starts on this computer');
  await shoot(page, 'dictionary-before');
  await where.locator('label', {hasText: 'Linux box'}).click();
  await page.locator('[data-dd-gloss]').click();
  const said = new Set();
  const look = async () => { const t = flat(await page.locator('[data-dd-said]').innerText().catch(() => '')); if (t) said.add(t); return t; };
  await seen(async () => /Glossing on Linux box/.test(await look()), 'the page says "Glossing on Linux box"', {every: 60});
  await shoot(page, 'dictionary-during');
  await seen(async () => { await look(); return await page.locator('[data-dd-gl]').count() >= 2; }, 'the glosses arrive', {ms: 60000, every: 100});
  console.log('  the line said:', [...said].join(' | '));
  const after = flat(await page.locator('#dd, main').first().innerText());
  eq((after.match(/Glossed on Linux box\./g) || []).length, 1, 'and after, the page says where it was glossed, once');
  await sleep(3000);                                   // the followed job's panel goes by itself
  await shoot(page, 'dictionary-after');
  /* 2 ---- the last choice is kept on this install, and run here it says so */
  const persian = await entry('fa', 'دست');
  await page.goto(`${mac.base}/dictionary/fa/e/${encodeURIComponent(persian)}`);
  await page.waitForSelector('[data-dd-where] input[type=radio]');
  check(await where.locator('label', {hasText: 'Linux box'}).locator('input').isChecked(), 'another entry starts on the Linux box: the last choice');
  check(!Object.keys(JSON.parse(Deno.readTextFileSync(mac.tree + '/config/sync/jobs-places.json'))).includes('translate'), 'kept per kind: nothing for the others');
  await where.locator('label', {hasText: 'This computer'}).click();
  await page.locator('[data-dd-gloss]').click();
  const begin = page.locator('[data-dd-gloss-start]');       // a pair never timed: the time is said, then Start
  await seen(async () => { if (await begin.count()) await begin.click().catch(() => {}); return !(await begin.count()) && /Glossing\b.*on this computer/.test(await look()); }, 'glossed here, the line says "on this computer"', {every: 80});
  await seen(async () => /Glossed on Mac\./.test(flat(await page.locator('main').innerText())), 'and after, by this computer\'s name', {ms: 40000});
  eq((flat(await page.locator('main').innerText()).match(/Glossed on Mac\./g) || []).length, 1, 'once');

  /* 3 ---- the chosen computer silent: said, and nothing chosen in its place */
  const fmal = await entry('fa', 'رفتن');
  await page.goto(`${mac.base}/dictionary/fa/e/${encodeURIComponent(fmal)}`);
  await page.waitForSelector('[data-dd-where] input[type=radio]');
  await where.locator('label', {hasText: 'Linux box'}).click();
  box.srv.pause();
  await page.locator('[data-dd-gloss]').click();
  await seen(async () => /Waiting for Linux box/.test(await look()), 'sent to a computer that is silent: it waits for that one', {ms: 25000});
  const take = page.locator('.pj-panel button', {hasText: 'Choose again'});
  await take.waitFor({timeout: 30000 * SLOW});
  console.log('  silent:', await look(), '|', flat(await page.locator('.pj-panel').innerText()));
  check(!/this computer/.test(await look()), 'and never moved to this one');
  const WAITS = /waiting for Linux box since \d\d:\d\d: it does not answer/i;
  check(WAITS.test(flat(await page.locator('.pj-panel').innerText())), 'the panel says since when it is waited for');
  check(await page.locator('.pj-panel button').allInnerTexts().then(t => t.join() === 'Cancel,Choose again'), 'with Cancel and Choose again');
  // the same sentence in the list of tasks, on another page and after a restart of this computer
  const other = await (await browser.newContext({viewport: {width: 1280, height: 860}})).newPage();
  await other.goto(mac.base + '/books/');
  const tasks = async () => (await (await fetch(mac.base + '/__activity')).json()).running.filter(t => /^job-/.test(t.id));
  const pill = other.locator('.pa-pill');
  await pill.click();
  await seen(async () => WAITS.test(flat(await other.locator('body').innerText())) && await other.locator('.pa-acts button', {hasText: 'Choose again'}).count(),
              'the list of tasks says the same on another page, with Choose again', {show: async () => flat(await other.locator('body').innerText()).slice(-300) + JSON.stringify(await tasks())});
  await other.screenshot(SHOTS ? {path: `${SHOTS}/tasks-silent.png`} : {});
  // there, the job is taken back and the page it was asked from is open again
  await other.locator('.pa-acts button', {hasText: 'Choose again'}).click();
  await other.waitForURL(/\/dictionary\/fa\/e\//);
  check(true, 'Choose again there opens the page it was asked from');
  await seen(async () => /Taken back/.test(await look()), 'and the job is taken back, which the first page says');
  await other.close();
  await page.locator('[data-dd-gloss]').click();       // sent once more, and taken back on its own page
  await take.waitFor({timeout: 30000 * SLOW});
  await shoot(page, 'dictionary-silent');
  await take.click();
  await seen(async () => /Taken back/.test(await look()), 'taken back by the person');
  await page.reload();
  await seen(async () => /Last time it ran on Linux box/.test(flat(await where.innerText().catch(() => ''))), 'the page says the last computer does not answer', {ms: 25000});
  check(await where.locator('input:checked').count() === 0, 'and nothing is chosen in its place');
  await shoot(page, 'dictionary-lost');
  box.srv.resume();

  /* 4 ---- sending off: one line, and one with the way to the switch */
  switches(mac, {send: false});
  await page.reload();
  await seen(async () => /Runs on this computer\./.test(flat(await where.innerText().catch(() => ''))), 'sending off: "Runs on this computer"', {ms: 20000});
  const off = flat(await where.innerText());
  check(/Linux box could be asked to do it, once sending jobs to paired computers is turned on here/.test(off) &&
        (await where.locator('a').getAttribute('href')) === '/settings/devices/#jobs', 'and that the Linux box could, with the switch: ' + off);
  await shoot(page, 'dictionary-off');
  switches(mac, {send: true});
}

/* "Translations run on" (a0.8.8): the Dictionary's Translate beside a paired computer that has a translator for the pair.
   The translators are real ones to the server, made up (tests/fixtures/translators): it-en, which no set-up has */
const TRANSLATORS = Deno.cwd() + '/tests/fixtures/translators/', LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
const translators = (one, two) => async () => {
  extra = {fake: {env: {PARSEH_TRANSLATORS: TRANSLATORS + one}}, boxFake: {env: {PARSEH_TRANSLATORS: TRANSLATORS + two}}};
  await pair();
  extra = null;
};
const option = name => page.locator('[data-dd-where-tr] option', {hasText: name});
// (an option's own word: Playwright's isDisabled answers for the select round it)
const shut = o => o.evaluate(x => x.disabled);
const translated = async () => flat(await page.locator('main').innerText()).split(LINE).length - 1;
async function translateOpen(q) {
  await page.goto(`${mac.base}/dictionary/it/e/${encodeURIComponent(await entry('it', q))}`);
  await page.waitForSelector('[data-dd-where] input[type=radio]');            // the gloss's own choice, which asks the same way
  await seen(async () => await option('Linux box').count() === 1, 'Translate offers the Linux box: "Translations run on"',
             {ms: 8000, show: async () => 'the place says "' + flat(await page.locator('[data-dd-where-tr]').innerText()) + '"'});
  check(/^Translations run on/.test(flat(await page.locator('[data-dd-where-tr]').innerText())) && !await shut(option('Linux box')), 'by name, and it can be chosen');
}
async function translateAwayPart() {
  /* the Linux box has a translator, this computer none */
  await translateOpen('casa');
  eq(await page.locator('[data-dd-where-tr] select').inputValue() === await option('Linux box').getAttribute('value'), true, 'none here: it starts on the Linux box');
  const mine = option('this computer');
  check(await shut(mine) && /Mac has no translator for Italian into English/.test(await mine.getAttribute('title')), 'this computer cannot, and why: ' + await mine.getAttribute('title'));
  await shoot(page, 'translate-away');
  await page.locator('[data-dd-translate]').click();
  await seen(async () => await translated() >= 2, 'translated on the Linux box, and the lines are here', {ms: 40000});
  const other = await post(mac, '/__jobs/where', {kind: 'translate', args: {from: 'it', to: 'hi'}});
  check(other.j.computers.length === 1 && other.j.computers[0].can === false && /Linux box has no translator for Italian into Hindi/.test(other.j.computers[0].why),
        'a pair it has no translator for: it is not offered, and why: ' + JSON.stringify(other.j.computers));
}
async function translateBothPart() {
  /* both have one: this computer the start, the Linux box to choose */
  await translateOpen('casa');
  eq(await page.locator('[data-dd-where-tr] select').inputValue(), 'here', 'a translator here too: it starts on this computer');
  await page.locator('[data-dd-where-tr] select').selectOption({label: 'Linux box'});
  await shoot(page, 'translate-both');
  const sent = page.waitForRequest(r => /\/dictionary\/api\/send$/.test(r.url()));
  await page.locator('[data-dd-translate]').click();
  eq(JSON.parse((await sent).postData()).kind, 'translate', 'the Linux box chosen: the passages are sent to it');
  await seen(async () => await translated() >= 2, 'and the lines are here', {ms: 40000});
}

/* PRESSED EARLY: Translate pressed before the server has said where it can run waits for that, and never decides by itself */
async function pressEarly() {
  let go; const held = new Promise(ok => { go = ok; }), ours = r => /"translate"/.test(r.request().postData() || '');
  await page.route('**/__jobs/where', async r => { if (ours(r)) await held; await r.continue().catch(() => {}); });
  await page.reload();
  await page.locator('[data-dd-translate]').click();
  await sleep(1000);                                   // the time a page that does not wait needs to go wrong: nothing to see in one that does
  go();
  await page.unroute('**/__jobs/where', {behavior: 'wait'}).catch(() => {});
}
async function translateEarlyPart() {
  await translateOpen('casa');
  const kept = page.waitForRequest(r => /\/__jobs\/where$/.test(r.url()) && /"keep"/.test(r.postData() || '')).then(r => r.response());
  await page.locator('[data-dd-where-tr] select').selectOption({label: 'Linux box'});
  await kept;
  const asked = [];
  page.on('request', r => { const m = /\/dictionary\/api\/(send|keep)$/.exec(r.url()); if (m) asked.push(m[1]); });
  await pressEarly();
  await seen(async () => await translated() >= 2, 'the Linux box remembered, Translate pressed early: the lines are here', {ms: 40000});
  eq(asked.join(), 'send', 'translated there, not here');
}

/* ONLY WHAT IS WRITTEN IN THE LANGUAGE LOOKED UP (a bilingual dictionary explains Persian in English): a reader of Italian,
   and a Linux box that translates only Persian into Italian */
async function passagesPair() {
  const only = {PARSEH_TRANSLATORS: TRANSLATORS + 'fixedline.py', PARSEH_FIXEDLINE_PAIRS: 'fa-it'};
  extra = {fake: {env: {PARSEH_TRANSLATORS: TRANSLATORS + 'pageline.py'}}, boxFake: {env: only}};
  await pair(tree => py('tests/dictdoor_harness.py', 'fixture', tree + '/dict', '--bilingual'));
  extra = null;
}
async function passagesPart() {
  await page.addInitScript(() => localStorage.setItem('parseh_dict_to_fa', 'it'));
  const open = async q => {
    const r = await (await fetch(`${mac.base}/dictionary/api/search?lang=fa&q=${encodeURIComponent(q)}`)).json();
    const id = (r.groups || []).flatMap(g => g.entries).map(e => e.id).filter(i => /bilingual/.test(i))[0] || r.entries[0].id;
    await page.goto(`${mac.base}/dictionary/fa/e/${encodeURIComponent(id)}`);
    await page.waitForSelector('ol.dd-senses');
    eq(await page.locator('[data-dd-to]').inputValue(), 'it', q + ' for a reader of Italian');
  };
  await open('ساختن');                                     // its one passage is English
  const said = flat(await page.locator('[data-dd-said]').innerText());
  check(/^Written in English: Translate and Gloss with Parseh are for what is written in Persian\.$/.test(said) &&
        await page.locator('[data-dd-translate],[data-dd-gloss],[data-dd-where] input,[data-dd-where-tr] select').count() === 0, 'English alone: the note, and nothing to press or choose: ' + said);
  await open('شدن');                                       // a Persian example, and two English definitions
  await seen(async () => await option('Linux box').count() === 1, 'the Persian example can go to the Linux box');
  const jobs = [];
  page.on('response', async r => { if (/\/dictionary\/api\/send$/.test(r.url())) jobs.push(...(await r.json()).jobs); });
  await pressEarly();
  await seen(async () => await translated() === 1, 'pressed early, it goes there, and its translation is here', {ms: 40000, show: async () => flat(await page.locator('main').innerText())});
  eq(jobs.length, 1, 'one job: no English was sent');
  await shoot(page, 'passages');
}

async function shelfOf(tree) {
  // the Persian fixture book and video, every gloss of both taken off
  await py('tests/glossjob_harness.py', 'build', tree);
  await py('-c', `
import sys, json, glob
sys.path[:0] = ['lib', 'youtube/lib', 'tests']
import texwrite as X, mobile_harness
from pathlib import Path
b = Path(sys.argv[1]) / 'root/books/persian/mini-fa'
p = str(b / 'ch1.tex')
for k, r in enumerate(X.read_chunks(p)):
    if r['macro'] != 'chp':
        X.edit_chunk(p, k, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
mobile_harness.built_reader(b)
for f in glob.glob(sys.argv[1] + '/root/youtube/videos/persian/*/annotations.json'):
    d = json.load(open(f, encoding='utf-8'))
    for s in d['segments']:
        for c in s.get('chunks') or []:
            for k in ('kana', 'tr', 'voc', 'en'):
                if k in c: c[k] = ''
    json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False)
`, tree);
}
// a recording of the book's first two subparagraphs, and its transcript with their times
const NARRATE = String.raw`
import json, os, sys, wave
sys.path[:0] = ['lib', 'tests']
import books, texparse
d = sys.argv[1] + '/root/books/persian/mini-fa'
b = books.Book(d)
subs = [x for ch in texparse.parse_book(b.main, b.lang) for p in ch.paragraphs for x in p.subs][:2]
os.makedirs(d + '/audio', exist_ok=True)
w = wave.open(d + '/audio/part1.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
w.writeframes((b'\0\0' * 800 + b'\0\x30\0\xd0' * 3600) * 10); w.close()
texts = [' '.join(getattr(c, 'fa', '') for c in x.chunks) for x in subs]
json.dump({'segments': [{'start': 4.0 * i, 'end': 4.0 * i + 3.5, 'text': t} for i, t in enumerate(texts)]},
          open(d + '/audio/part1.json', 'w', encoding='utf-8'), ensure_ascii=False)
m = json.load(open(d + '/book.json', encoding='utf-8'))
m['audio'] = 'audio/part1.wav'; m['transcript'] = 'audio/part1.json'
m['narrations'] = [{'id': 'n1', 'audio': 'audio/part1.wav', 'transcript': 'audio/part1.json', 'from': subs[0].num, 'to': subs[-1].num}]
json.dump(m, open(d + '/book.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
import mobile_harness
from pathlib import Path
mobile_harness.built_reader(Path(d))
`;
const FAKE_YT = `window.YT = {Player: function (el, o) { var self = this;
  this.getCurrentTime = function () { return 0; }; this.getDuration = function () { return 600; }; this.seekTo = this.playVideo = this.pauseVideo =
  this.setPlaybackRate = this.mute = this.unMute = function () {}; this.getPlayerState = function () { return 2; };
  this.getPlaybackRate = function () { return 1; }; this.isMuted = function () { return false; };
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20); }};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;
const line = async () => flat(await page.locator('#rgownline').textContent().catch(() => ''));
let w;
const LINUX = /Linux box: Dictionaries, Word analyzer/;
async function choice(sel) {                                 // the choice in this place, once it is drawn with both
  await seen(async () => LINUX.test(flat(await page.locator(sel).innerText().catch(() => ''))), 'both computers offered in ' + sel, {every: 100});
  return page.locator(sel);
}
const pick = (loc, name) => loc.locator('label', {hasText: name}).click();

async function shelfPair() {
  const also = narrated;
  await pair(also ? async t => { await shelfOf(t); await py('-c', NARRATE, t); } : shelfOf);
  await page.context().route(/^https?:\/\/(?!localhost[:/])/, r => r.request().url() === 'https://www.youtube.com/iframe_api'
    ? r.fulfill({contentType: 'text/javascript', body: FAKE_YT}) : r.abort());

}

async function readerPart() {
  /* the reader's gloss a stretch */
  await page.goto(mac.base + '/books/persian/mini-fa/reader/');
  await page.click('#rgn');
  await page.click('#rgwayown');
  w = await choice('#rgownwhere');
  check(/gloss on this computer/.test(await page.textContent('#rgowngo')), 'the reader\'s button names the place: ' + await page.textContent('#rgowngo'));
  const ch = page.locator('#rgbox .oltree > li.ol-ch').first();
  if ((await ch.getAttribute('aria-expanded')) === 'false') await ch.locator(':scope > .olr > .oltw').click();
  await ch.locator('li[aria-expanded="false"]').last().locator(':scope > .olr > .oltw').click();
  await ch.locator('li.ol-s').last().locator(':scope > .olr').click();                   // its last sentence
  await seen(async () => /on this computer/.test(await page.textContent('#rgownest')), 'here, it is timed here first', {ms: 20000});
  await w.scrollIntoViewIfNeeded();
  await shoot(page, 'reader-before');
  await pick(w, 'Linux box');
  check(/^gloss on Linux box$/.test(await page.textContent('#rgowngo')) && !(await page.textContent('#rgownest')), 'the Linux box chosen: the button says it, and nothing is timed here');
  await page.click('#rgowngo');
  await seen(async () => /^Glossing on Linux box/.test(await line()), 'the reader says "Glossing on Linux box"', {every: 60, ms: 30000});
  await shoot(page, 'reader-during');
  await seen(async () => /^Done on Linux box: the glosses are back here/.test(await line()), 'and "Done on Linux box"', {ms: 45000});
  await shoot(page, 'reader-after');
  await page.reload();
  await page.click('#rgn');
  await seen(async () => /made on Linux box\./.test(await page.textContent('#rgownmade')), 'the page opened again says where the book was glossed', {ms: 20000});

}

async function playerPart() {
  /* the player */
  const vid = [...Deno.readDirSync(mac.tree + '/root/youtube/videos/persian')][0].name;
  await page.goto(`${mac.base}/youtube/v/${vid}/`);
  await page.waitForSelector('#segs .seg');
  await page.click('#rgn');
  await page.click('#rgwayown');
  w = await choice('#rgownwhere');
  for (const i of [0, 1]) await page.locator(`#segs .seg[data-i="${i}"]`).click({position: {x: 8, y: 8}});
  await pick(w, 'Linux box');
  check(/^gloss on Linux box$/.test(await page.textContent('#rgowngo')), 'the player\'s button names the place: ' + await page.textContent('#rgowngo'));
  await w.scrollIntoViewIfNeeded();
  await shoot(page, 'player-before');
  await page.click('#rgowngo');
  await seen(async () => /^Glossing on Linux box/.test(await line()), 'the player says "Glossing on Linux box"', {every: 60, ms: 30000});
  await shoot(page, 'player-during');
  await seen(async () => /^Done on Linux box/.test(await line()), 'and "Done on Linux box"', {ms: 60000});
  await pick(w, 'This computer');
  await page.locator('#rgregloss').check();
  await seen(async () => await page.isEnabled('#rgowngo'), 'a second press possible');
  await page.click('#rgowngo');
  await seen(async () => /^(Glossing|Starting) on this computer/.test(await line()), 'run here, the player says "on this computer": ' + await line(), {every: 40, ms: 20000});

}

async function textsPart() {
  /* the Texts shelf */
  await page.goto(mac.base + '/texts/');
  await page.fill('.tx-paste', 'سلام دنیا. من کتاب را خواندم.');
  await page.locator('.tx-row select').first().selectOption('fa');
  w = await choice('.tx-where');
  await pick(w, 'Linux box');
  await shoot(page, 'texts-before');
  await page.click('.tx-go');
  const tx = async () => flat(await page.locator('.tx-line').innerText().catch(() => ''));
  await seen(async () => /^Glossing on Linux box/.test(await tx()), 'the text says "Glossing on Linux box"', {every: 60, ms: 30000});
  await shoot(page, 'texts-during');
  await seen(async () => /Glossed on Linux box\./.test(flat(await page.locator('.tx-made').innerText().catch(() => ''))), 'and after, where it was glossed', {ms: 60000});
  await shoot(page, 'texts-after');

}

async function addPart() {
  /* Add a book, and Add a video, with "Parseh itself" */
  await page.goto(mac.base + '/books/add/?path=new');
  await page.selectOption('#lang', 'fa');
  w = await choice('#mkownwhere');
  await pick(w, 'Linux box');
  await seen(async () => /gloss it on Linux box/.test(await page.textContent('#mkown')), 'Add a book\'s button names the place');
  await w.scrollIntoViewIfNeeded();
  await shoot(page, 'add-book-before');
  await page.fill('#title', 'کتاب آزمون');
  await page.fill('#title_latin', 'Ketab-e azmun');
  await page.fill('#chtext', 'من کتاب را خواندم. او به خانه رفت.\n\nهوا سرد بود. ما چای نوشیدیم.');
  await page.click('#mkown');
  await page.waitForURL(/\/reader\/(#parseh-gloss)?$/, {timeout: 60000 * SLOW});
  await seen(async () => /on Linux box/.test(await line()), 'the new book, glossed there: ' + await line(), {ms: 40000});

  await page.goto(mac.base + '/youtube/add/?src=yt');
  await page.click('#q2 .path[data-by="own"]');
  await page.selectOption('#lang', 'fa');
  w = await choice('#ownwhere');
  await seen(async () => /gloss it on Linux box/.test(await page.textContent('#empty')), 'Add a video\'s button names the place');
  await w.scrollIntoViewIfNeeded();
  await shoot(page, 'add-video-before');
  await page.fill('#url', 'https://www.youtube.com/watch?v=Ab123456789');
  await page.evaluate(() => { for (const [i, v] of [['ov_title', 'A test'], ['ov_channel', 'Nobody']]) {
    const el = document.getElementById(i); el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); } });
  await page.fill('#transcript', '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n0:09\nمن کتاب را خواندم\n');
  await page.click('#empty');
  await page.waitForURL(/\/youtube\/v\/[^/]+\//, {timeout: 60000 * SLOW});
  await seen(async () => /on Linux box/.test(await line()), 'the new video, glossed there: ' + await line(), {ms: 40000});
}

/* THE OTHER KINDS: the reader's build, the timings' estimate, a studio document's PDF, how common each meaning is, the
   review by an AI assistant */
const CAPS = {latex: true, reader: true, compilers: ['xelatex'], estimate: true, ffmpeg: true, gloss_count: ['fa-en'], reviews: true};
async function othersPair() {
  extra = {mac: CAPS, box: CAPS, fake: {run_seconds: 2}, boxFake: {count: true}};
  await shelfPair();
  extra = null;
  await py('-c', String.raw`
import json, os, sys, glob
sys.path[:0] = ['lib', 'youtube/lib', 'tests']
import glossjob, glossland
import test_glossdoubt as D
root = sys.argv[1] + '/root/'
d = root + 'books/persian/mini-fa'
first, last = glossjob.whole('book', d)
_c, units = glossland._units('book', d, first, last)
import texwrite as X
p = d + '/ch1.tex'
for k, r in enumerate(X.read_chunks(p)):
    if r['macro'] != 'chp' and k < 8: X.edit_chunk(p, k, {f: 'x' for f in ('tr', 'en') if f in r['fields']})
_c, units = glossland._units('book', d, first, last)
chs = [(u, c) for u in units for c in u['chunks'] if c['fa'].strip() and c['vals']['en'].strip()][:3]
json.dump({'v': 1, 'chunks': {'%s#%s' % (u['key'], c['j']): D.record(c, D.doubt(silent=True)) for u, c in chs}},
          open(os.path.join(d, glossjob.RECORD), 'w', encoding='utf-8'), ensure_ascii=False)
for v in glob.glob(root + 'youtube/videos/persian/*/'):
    peaks = [0.9 if (i // 20) % 5 else 0.02 for i in range(20 * 60)]
    json.dump({'rate': 20, 'peaks': peaks}, open(v + 'waveform.json', 'w'))
`, mac.tree);
}
const sel = host => page.locator(host + ' select');
async function compact(host, name) {                    // the one-line choice: both there, then the one named
  await seen(async () => (await sel(host).locator('option').allInnerTexts()).join('|').includes('Linux box'), 'both computers offered in ' + host, {every: 100});
  if (name) await sel(host).selectOption({label: name});
}
const toasts = () => page.evaluate(() => [...document.querySelectorAll('.toast,#toast,#editmsg,[role=status]')].map(e => e.textContent).join(' | '));

const tl = async () => flat(await page.locator('.tl-stat').textContent());
/* THE FIRST TIME A BROWSER OPENS A PAGE WITH THE CHOICE IN ITS BAR (a0.8.8): drawn once the answer came, the choice
   added a row to the bar and pushed the text 42 px down.  The computers were asked before (lib/jobplace.py warm), and what
   they said comes with the page.  Every frame is looked at, in a browser that has never been here, FROM THE FIRST ONE WITH
   THE TEXT IN IT: only the 20 before the answer were, and a slow computer, whose first frame came after it, showed what the
   others hid -- each control that a script of its own puts in the bar pushed the text down too (lib/parseh.js barRoom).
   So those scripts are held until the text has been drawn, and the answer until they are in: no delay is guessed. */
const LATE = /\/lib\/(jobs|pagesettings|gear-reader|later|later-cards|later-reader|vocab|vocab-reader|names-reader|written|mobilereader|narrctl)\.js/;
const LATE_DOC = /\/(static\/gear|lib\/jobs)\.js/;      // the guide link and the "?" are asked for before the page is drawn (lib/guidelink.js, lib/explain.js)
async function firstOpening(url, host, bar, text, what, {phone = true, late = LATE, whole = ['.pg-gear', '.later-btn', '.vocab-btn', '.px-guide', '#nmdoor', '#dictmode:not([hidden])'], more = [], least = 6, zoom = 0, only = null} = {}) {
  for (const t = Date.now(); Date.now() - t < 60000 && !await Deno.stat(mac.tree + '/config/sync/jobs-before.json').catch(() => null); await sleep(200));
  const forms = [['a computer', {viewport: {width: 1280, height: 860}}], ['a narrow window', {viewport: {width: 700, height: 860}}],
                 ['a phone', {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}]];
  for (const [form, opts] of only || forms.slice(0, phone ? 3 : 2)) for (const theme of only ? ['light'] : ['light', 'dark']) {
    const ctx = await browser.newContext({...opts, colorScheme: theme}), p = await ctx.newPage(), tag = `${what}, ${form}, ${theme}, a browser's first time`;
    await p.addInitScript(([host, bar, text, zoom]) => {
      if (zoom) localStorage.setItem('parseh_zoom', String(zoom));
      const S = window.__bar = [];
      (function f() {
        const h = document.querySelector(bar), t = document.querySelector(text), w = document.querySelector(host);
        if (h && t && t.getClientRects().length) S.push([Math.round(h.getBoundingClientRect().height), Math.round(t.getBoundingClientRect().top + scrollY), !!(w && w.querySelector('select:not([disabled])'))]);
        requestAnimationFrame(f);
      })();
    }, [host, bar, text, zoom]);
    let drawn, ready, held = 0;
    const isDrawn = new Promise(r => { drawn = r; }), isReady = new Promise(r => { ready = r; });
    await p.route(late, async r => { held++; await isDrawn; await r.continue().catch(() => {}); });
    await p.route(/__jobs\/where/, async r => { await isReady; await r.continue().catch(() => {}); });
    await p.goto(mac.base + url, {waitUntil: 'commit'});
    await seen(() => p.evaluate(() => (window.__bar || []).length > 2), `${tag}: the text is on the screen`, {every: 30});
    const first = await p.evaluate(() => __bar.at(-1));
    drawn();
    await p.waitForLoadState('load');
    // the choice too, as it was the last time: it is drawn while the answer is still held
    await seen(() => p.evaluate(([bar, all]) => all.every(x => document.querySelector(bar + ' ' + x)), [bar, [...whole, ...more, host + ' select']]), `${tag}: the bar's own controls are in it`);
    const early = await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(__bar.at(-1))))));
    ready();
    await seen(() => p.evaluate(h => [...document.querySelectorAll(h + ' option')].map(o => o.textContent).join().includes('Linux box'), host), `${what}, ${form}: the choice is there`);
    await seen(() => p.evaluate(() => __bar.some(x => x[2])), `${what}, ${form}: and to be used`);
    await sleep(300);
    const got = await p.evaluate(() => { const S = __bar, z = S.at(-1); return {first: S[0], last: z, frames: S.length, text: Math.max(...S.map(x => Math.abs(x[1] - z[1])))}; });
    check(held >= least && !first[2] && (phone ? first[0] < got.last[0] : first[0] === got.last[0]), `${tag}: the text was drawn before the bar's scripts had come${phone ? '' : ', and the bar as tall as with them'} (${held} scripts held; the bar ${first[0]}px, then ${got.last[0]}px)`);
    check(!early[2] && Math.abs(early[0] - got.last[0]) <= 1, `${tag}: the bar keeps its height when the answer comes`, JSON.stringify([early, got.last]));
    check(got.text <= 1, `${tag}: the text keeps its place from the first frame it is in (${got.text}px; ${JSON.stringify(got)})`);
    if (SHOTS) await p.screenshot({path: `${SHOTS}/first-${phone ? '' : 'doc-'}${form.replace(/ /g, '-')}-${theme}.png`});
    await ctx.close();
  }
}

/* THE PHONE'S SHEET, OR THE GEAR'S, SLOWER THAN THE TEXT (12-29: a slow run, the second opening, 190 px): the bar was measured without it,
   as the browser's.  The sheet is held until nothing else has come for a while; no worker, which would answer
   the second time by itself. */
async function slowSheet(url, opts, sheet) {
  const ctx = await browser.newContext({...opts, serviceWorkers: 'block'}), p = await ctx.newPage();
  let held = 0, last = 0;
  for (const e of ['request', 'requestfinished', 'requestfailed']) p.on(e, () => { last = Date.now(); });
  await ctx.route('**/' + sheet, async r => { held++; while (Date.now() - last < 1500) await sleep(50); await r.continue().catch(() => {}); });
  await p.addInitScript(() => {
    localStorage.setItem('parseh_mode', 'mobile');
    const S = window.__at = [];
    (function f() { const t = document.querySelector('.para'); if (t) S.push(Math.round(t.getBoundingClientRect().top + scrollY)); requestAnimationFrame(f); })();
  });
  for (const time of ['first', 'second']) {
    held = 0;
    await p.goto(mac.base + url);
    await seen(() => p.evaluate(() => !!document.querySelector('header .pg-gear') && !!document.querySelector('link[data-pg-style]')?.sheet), 'the bar is whole, and the gear\'s sheet in');
    await sleep(300);
    const got = await p.evaluate(() => ({moved: Math.max(...__at.map(y => Math.abs(y - __at.at(-1)))), bar: document.querySelector('header').offsetHeight, room: parseFloat(getComputedStyle(document.body).paddingTop)}));
    check(held === 1 && got.moved <= 1 && got.room === got.bar + 6, `the reader, the mobile pages, ${sheet} slower than the text, the ${time} time: the text keeps its place and no room is left empty`, JSON.stringify([held, got]));
  }
  await ctx.close();
}

/* THE ROOM OF THE BAR AFTER THE FIRST TIME (lib/parseh.js barRoom): the height it had here is the one it opens with, bars
   put away stay away from the first frame, and the room goes with the bar when a person puts it away or turns the page. */
async function openingAgain(url) {
  for (const [form, opts] of [['a computer', {viewport: {width: 1000, height: 860}}],
                              ['the mobile pages', {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}]]) {
    const ctx = await browser.newContext(opts), p = await ctx.newPage(), mobile = form === 'the mobile pages';
    await p.addInitScript(m => {
      if (m) localStorage.setItem('parseh_mode', 'mobile');
      const S = window.__at = [];
      (function f() { const t = document.querySelector('.para'); if (t) S.push(Math.round(t.getBoundingClientRect().top + scrollY)); requestAnimationFrame(f); })();
    }, mobile);
    const open = async () => {
      await p.goto(mac.base + url);
      await seen(() => p.evaluate(m => !!document.querySelector('header .pg-gear') && (m || !!document.querySelector('header #dictmode:not([hidden])')), mobile), `${form}: the bar is whole`);
      await sleep(300);
      return await p.evaluate(() => { const h = document.querySelector('header').offsetHeight, z = __at.at(-1); return {moved: Math.max(...__at.map(y => Math.abs(y - z))), bar: h, room: parseFloat(getComputedStyle(document.body).paddingTop), at: z}; });
    };
    const one = await open(), two = await open(), kept = await p.evaluate(() => localStorage.getItem('bk_barroom'));
    check(one.moved <= 1 && two.moved <= 1, `the reader, ${form}: the text keeps its place, the first time and the second`, JSON.stringify([one, two]));
    check(two.room === two.bar + 6 && !Object.keys(JSON.parse(kept || '{}')).length, `the reader, ${form}: the room is the bar's own height, measured right and so with nothing kept`, JSON.stringify([two, kept]));
    if (mobile) { await ctx.close(); for (const s of ['mobile.css', 'pagesettings.css']) await slowSheet(url, opts, s); continue; }
    await p.click('#bars');
    await sleep(200);
    eq(await p.evaluate(() => getComputedStyle(document.body).paddingTop), '6px', 'the reader: the bars put away, their room goes with them');
    const away = await open();
    check(away.moved <= 1 && away.room === 6, 'the reader: put away the last time, they are away from the first frame', JSON.stringify(away));
    await p.click('#barsback');
    await sleep(200);
    const back = await p.evaluate(() => [document.querySelector('header').offsetHeight + 6, parseFloat(getComputedStyle(document.body).paddingTop)]);
    check(back[0] === back[1] && back[0] > 60, 'the reader: brought back, the text starts below them', JSON.stringify(back));
    await open();
    await p.setViewportSize({width: 520, height: 860});
    await sleep(400);
    const turned = await p.evaluate(() => [document.querySelector('header').offsetHeight + 6, parseFloat(getComputedStyle(document.body).paddingTop)]);
    check(turned[0] === turned[1] && turned[0] !== one.room, 'the reader: another width of the window, another room', JSON.stringify(turned));
    await ctx.close();
  }
}

/* OTHER BOOKS, AND A ZOOM.  A Japanese book's bar has a button more, and an English one here has no dictionary, which the
   server says with the page.  Then the same page told the opposite, as by something no page can know beforehand: the
   first time there is a row too much, the next there is not, and what was learnt is not worn when the bar is another --
   here, at another zoom. */
const OTHERS = String.raw`
import sys, shutil
sys.path[:0] = ['lib', 'youtube/lib', 'tests']
import mobile_harness
from pathlib import Path
for f in ('english/mini-en', 'japanese/mini-ja'):
    d = Path(sys.argv[1]) / 'root/books' / f
    shutil.copytree('tests/fixtures/books/' + f, d, ignore=shutil.ignore_patterns('reader', '.reader-key', '*.pdf', '*.aux', '*.log'))
    mobile_harness.built_reader(d)
`;
async function otherBooks() {
  await py('-c', OTHERS, mac.tree);
  await firstOpening('/books/japanese/mini-ja/reader/', '#buildwhere', 'header', '.para', 'a Japanese book', {more: ['.cd-toggle'],
    only: [['a computer', {viewport: {width: 1280, height: 860}}], ['a narrow window', {viewport: {width: 360, height: 860}}]]});
  for (const [zoom, width] of [[70, 1280], [125, 700], [200, 1280], [200, 1000]])
    await firstOpening('/books/persian/mini-fa/reader/', '#buildwhere', 'header', '.para', `the reader at ${zoom} %`, {zoom, only: [[width + ' px', {viewport: {width, height: 860}}]]});
  const ctx = await browser.newContext({viewport: {width: 600, height: 860}}), p = await ctx.newPage();
  await p.addInitScript(() => { const S = window.__at = []; (function f() { const t = document.querySelector('.para'); if (t) S.push(Math.round(t.getBoundingClientRect().top + scrollY)); requestAnimationFrame(f); })(); });
  const open = async () => {
    await p.goto(mac.base + '/books/english/mini-en/reader/');
    await seen(() => p.evaluate(() => !!document.querySelector('header .pg-gear') && !!document.querySelector('header #nmdoor') && !!document.querySelector('#buildwhere select:not([disabled])')), 'the English book: the bar is whole');
    await sleep(300);
    return await p.evaluate(() => ({gap: parseFloat(getComputedStyle(document.body).paddingTop) - 6 - document.querySelector('header').offsetHeight, moved: Math.max(...__at.map(y => Math.abs(y - __at.at(-1)))), kept: Object.values(JSON.parse(localStorage.getItem('bk_barroom') || '{}'))}));
  };
  const said = await open();
  check(said.moved <= 1 && said.gap === 0 && !said.kept.length, 'a book with no dictionary, the first time: no room is kept for its button', JSON.stringify(said));
  await p.route('**/mini-en/reader/', async r => { const a = await r.fetch(), h = a.headers(); h['set-cookie'] = 'parseh_help=1/books/english/mini-en/reader/; Path=/'; await r.fulfill({response: a, headers: h}); });
  const one = await open(), two = await open();
  check(one.moved <= 1 && one.gap > 0 && one.gap <= 45, 'told it has one, the first time: a row too much under the bar, and the text still', JSON.stringify(one));
  check(two.moved <= 1 && two.gap === 0 && two.kept.length === 1, 'and the second time none: the height it came to is kept for this book', JSON.stringify(two));
  await p.evaluate(() => localStorage.setItem('parseh_zoom', '80'));
  const three = await open();
  check(three.moved <= 1 && three.gap === 0, 'at another zoom the height kept is not worn', JSON.stringify(three));
  await ctx.close();
}

async function buildsPart() {
  await firstOpening('/books/persian/mini-fa/reader/', '#buildwhere', 'header', '.para', 'the reader');
  await openingAgain('/books/persian/mini-fa/reader/');
  await otherBooks();
  await page.goto(mac.base + '/books/persian/mini-fa/reader/');
  await compact('#buildwhere', 'Linux box');
  await shoot(page, 'build-before');
  await page.click('#buildhtml');
  await seen(async () => /on Linux box/.test(flat(await page.textContent('#editmsg'))), 'the reader says the build is on the Linux box', {every: 80, ms: 45000});
  await shoot(page, 'build-during');
  await seen(async () => /rebuilt on Linux box|built on Linux box/.test(flat(await page.textContent('#editmsg'))), 'and after, that it was built there: ', {ms: 30000});
  console.log('  build:', flat(await page.textContent('#editmsg')));
}

async function estimatePart() {
  const vid = [...Deno.readDirSync(mac.tree + '/root/youtube/videos/persian')][0].name;
  await page.goto(`${mac.base}/youtube/v/${vid}/`);
  await page.waitForSelector('#segs .seg');
  await page.click('#captimes');
  await page.click('[data-x="by-sound"]');
  await compact('.tl-where', 'Linux box');
  await shoot(page, 'estimate-before');
  await page.click('[data-x="rest"]');
  await seen(async () => /on Linux box/.test(await tl()), 'the timings sheet says it reads on the Linux box', {every: 30, ms: 20000, show: tl});
  await shoot(page, 'estimate-during');
  await seen(async () => /from the sound on Linux box/.test(await tl()) && !/estimating/.test(await tl()), 'and after, where it was estimated', {ms: 40000, show: tl});
  await shoot(page, 'estimate-after');
}

async function studioPart() {
  const made = await post(mac, '/studio/api/docs', {markdown: '---\ntitle: A page\nlanguage: english\n---\n\n# A page\n\nSome words.\n'});
  const id = made.j.id || (made.j.meta || {}).id;
  const ex = await post(mac, '/studio/api/docs', {markdown: '---\ntitle: A page with an exercise\nlanguage: english\n---\n\n# A page\n\n:::exercise single-choice\nprompt: Which one is a shop?\n- [x] a bookshop\n- [ ] a cloud\n:::\n'});
  // a phone's layout has no such bar
  for (const [doc, what, more] of [[id, 'a studio document', []], [ex.j.id || (ex.j.meta || {}).id, 'a studio document with an exercise', ['#btn-add-all:not([hidden])']]])
    await firstOpening(`/studio/doc/${doc}`, '#build-where', 'header.topbar', '.metabar', what, {phone: false, late: LATE_DOC, whole: ['.pg-gear', '.px-guide', ...more], least: 2});
  await page.goto(`${mac.base}/studio/doc/${id}`);
  await compact('#build-where', 'Linux box');
  await shoot(page, 'studio-before');
  await page.click('#btn-build');
  await seen(async () => /Compiling on Linux box/.test(await page.textContent('#btn-build')), 'the button says "Compiling on Linux box…"', {every: 40});
  await shoot(page, 'studio-during');
  await seen(async () => /PDF built on Linux box/.test(await toasts()), 'and after, "PDF built on Linux box"', {every: 100, ms: 60000});
}

async function readingPart() {
  await page.goto(mac.base + '/settings/reading-help/#lang-fa');
  const row = page.locator('[data-gc="fa-en"]');
  await seen(async () => /Linux box/.test(flat(await row.innerText().catch(() => ''))), 'the count offers the Linux box', {ms: 25000});
  await row.scrollIntoViewIfNeeded();
  await shoot(page, 'count-before');
  eq((flat(await row.innerText()).match(/no sentences people translated/g) || []).length, 1, 'why this computer cannot count is said once: ' + flat(await row.locator('.gc-where').innerText()));
  await row.locator('label', {hasText: 'Linux box'}).click();
  await row.locator('[data-gc-do="start"]').click();
  await seen(async () => /on Linux box/i.test(flat(await row.locator('.gc-sent').innerText().catch(() => ''))), 'the row says it is counted on the Linux box: ', {every: 80, ms: 20000});
  await shoot(page, 'count-during');
  await seen(async () => /Counted on Linux box/.test(flat(await row.innerText())), 'and after, "Counted on Linux box"', {ms: 30000});
  await shoot(page, 'count-after');

  await page.goto(mac.base + '/books/persian/mini-fa/reader/');
  await page.click('#rgn');
  await page.locator('button', {hasText: 'Have an AI assistant review'}).first().click();
  const box_ = page.locator('.pr-box');
  await seen(async () => /Linux box/.test(flat(await box_.innerText())), 'the review offers the Linux box', {ms: 20000});
  await shoot(page, 'review-before');
  await box_.locator('.pj-where label', {hasText: 'Linux box'}).click();
  const go = box_.locator('button', {hasText: 'Prepare the review on Linux box'});
  await go.waitFor();
  await go.click();
  await seen(async () => /(Ready on|Not prepared|Linux box: )/.test(flat(await box_.innerText())), 'the dialog follows it there', {every: 60, ms: 20000});
  await seen(async () => /Ready on Linux box/.test(flat(await box_.innerText())), 'and says where the folder is', {ms: 40000});
  await shoot(page, 'review-after');
}

/* A LINUX BOX WITH a0.8.7, which prepares what Parseh doubted and no more, and never an entry (docs/sync.md, `review`) */
async function olderPair() {
  extra = {box: {reviews: true}};
  await pair();
  extra = null;
}
async function olderPart() {
  const box_ = page.locator('.pr-box'), text = async () => flat(await box_.innerText().catch(() => ''));
  const theirs = box_.locator('.pj-where label', {hasText: 'Linux box'}), prep = box_.locator('button', {hasText: /^Prepare the folder/});
  const review = async () => {
    await page.goto(at);
    const asked = page.waitForResponse(r => /__jobs\/where$/.test(r.url()) && r.request().postDataJSON().kind === 'review');
    await page.locator('[data-dd-review]').click();
    const j = await (await asked).json();
    await prep.waitFor();
    await sleep(300);
    return j;
  };
  const at = `${mac.base}/dictionary/it/e/${encodeURIComponent(await entry('it', 'casa'))}`;
  await page.goto(at);
  await page.waitForSelector('[data-dd-where] input[type=radio]');
  await page.locator('[data-dd-gloss]').click();
  await page.locator('[data-dd-gloss-start]').click();
  await page.locator('[data-dd-review]').waitFor({timeout: 60000});
  const there = (await review()).computers[0].id;
  await shoot(page, 'older-entry');
  eq(await theirs.locator('input:enabled').count(), 0, 'the review of an entry does not offer the Linux box');
  check(await prep.isEnabled(), 'this computer prepares it');
  // the last review, of a book, was prepared there: nothing is chosen in its place, and nothing runs until a person chooses
  await post(mac, '/__jobs/where', {kind: 'review', args: {}, keep: there});
  await review();
  await seen(async () => /Choose where it runs/.test(await text()), 'the last place cannot do this one: the choice is asked', {ms: 8000, show: text});
  await shoot(page, 'older-entry-last');
  check(!await theirs.locator('input').isEnabled() && /Linux box has an older Parseh, which cannot do this/.test(await theirs.innerText()), 'the Linux box still not offered, and why');
  check(!await prep.isEnabled(), 'and nothing is prepared before it');
  await box_.locator('.pj-where label', {hasText: 'This computer'}).click();
  await seen(() => prep.isEnabled(), 'chosen, it can be');
}
/* the same for a book: the box is offered, for the one level it knows */
async function olderBookPart() {
  const box_ = page.locator('.pr-box'), text = async () => flat(await box_.innerText().catch(() => ''));
  await page.goto(mac.base + '/books/persian/mini-fa/reader/');
  await page.click('#rgn');
  await page.locator('button', {hasText: 'Have an AI assistant review'}).first().click();
  await box_.locator('.pj-where label', {hasText: 'Linux box'}).click();
  const go = box_.locator('[data-pr-send]');
  await go.waitFor();
  await box_.locator('[data-pr-level=all] input').click();
  await seen(async () => /Linux box is an older version: it can prepare only what Parseh doubted/.test(await text()), 'everything: said to be more than it can', {show: text});
  check(await go.isDisabled(), 'and it cannot be pressed');
  await shoot(page, 'older-book');
  await box_.locator('[data-pr-level=doubted] input').click();
  await seen(async () => await go.isEnabled(), 'what Parseh doubted: it can', {show: text});
}

async function narrationPair() {
  extra = {mac: {...CAPS, narration: true}, box: {...CAPS, narration: true}, fake: {}};
  narrated = true;
  await shelfPair();
  extra = null; narrated = false;
}
async function narrationPart() {
  // a book with a recording, a browser's first time: its bar has the recording's buttons, and here, with no time yet, the recording too
  await firstOpening('/books/persian/mini-fa/reader/', '#buildwhere', 'header', '.para', 'a book with a recording', {more: ['.nc-skip', '.nc-chip', '#scrub:not([hidden])'],
    only: [['a wide window', {viewport: {width: 1920, height: 860}}], ['a computer', {viewport: {width: 1280, height: 860}}], ['a narrow window', {viewport: {width: 700, height: 860}}],
           ['a phone', {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}]]});
  await page.goto(mac.base + '/books/persian/mini-fa/reader/');
  await page.click('#narr');
  const row = page.locator('#narrbox .nitem').first();
  await seen(async () => (await row.locator('.nwhere option').allInnerTexts()).includes('Linux box'), 'both computers offered beside "align"', {ms: 20000});
  await row.locator('.nwhere select').selectOption({label: 'Linux box'});
  await shoot(page, 'narration-before');
  const ns = async () => flat(await row.locator('.nsay').textContent().catch(() => ''));
  await row.locator('[data-x="align"]').click();
  await seen(async () => /aligning on Linux box/.test(await ns()), 'the row says "aligning on Linux box"', {every: 40, show: ns});
  await shoot(page, 'narration-during');
  await seen(async () => /aligned on Linux box/.test(await ns()), 'and after, "aligned on Linux box"', {ms: 60000, show: ns});
  check(Object.keys(JSON.parse(Deno.readTextFileSync(mac.tree + '/root/books/persian/mini-fa/timings.json')).subs).length > 0, 'the times made there are in the book here');
}

/* THE SAME PAGES IN ANOTHER DEVICE'S BROWSER, and in the phone layout: this computer is named there */
async function formsPair() {
  extra = {mac: CAPS, box: CAPS, fake: {remote: true}};
  await shelfPair();
  extra = null;
}
async function formsPart() {
  const id = await entry('fa', 'دست');
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true,
                                        extraHTTPHeaders: {'X-Test-Remote': '1'}});
  page = await ctx.newPage();
  page.setDefaultTimeout(12000 * SLOW);
  page.on('pageerror', e => errors.push(String(e)));
  for (const [what, url, host, open] of [
    ['the Dictionary', `/dictionary/fa/e/${encodeURIComponent(id)}`, '[data-dd-where]'],
    ['the Dictionary, phone layout', `/dictionary/fa/e/${encodeURIComponent(id)}`, '[data-dd-where]'],
    ['the Texts shelf, phone layout', '/texts/', '.tx-where', async () => { await page.fill('.tx-paste', 'سلام دنیا.'); await page.locator('.tx-row select').first().selectOption('fa'); }],
    ['the reader, phone layout', '/books/persian/mini-fa/reader/', '#rgownwhere', async () => { await page.evaluate(() => document.querySelector('#rgn').click()); await page.evaluate(() => document.querySelector('#rgwayown').click()); }],
  ]) {
    if (/phone layout/.test(what)) await page.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
    const r = await page.goto(mac.base + url);
    if (r.status() !== 200) { check(false, what + ': ' + r.status()); continue; }
    if (open) await open();
    const at = page.locator(host).first();
    await seen(async () => /Linux box/.test(flat(await at.innerText().catch(() => ''))), what + ' offers both on another device', {show: async () => flat(await at.innerText().catch(() => 'none')) + page.url()});
    const t = flat(await at.innerText());
    check(/Mac: Dictionaries · not timed yet on Mac/.test(t) && !/[Tt]his computer/.test(t), what + ': this computer by its name: ' + t.slice(0, 160));
    const small = await at.locator('label.pj-place, select').evaluateAll(els => els.map(e => e.getBoundingClientRect()).filter(b => b.height && b.height < 43).length);
    check(small === 0, what + ': each choice is tall enough for a finger');
    check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), what + ': nothing wider than the screen');
    await at.scrollIntoViewIfNeeded();
    if (SHOTS) for (const theme of ['light', 'dark']) {
      Deno.mkdirSync(SHOTS, {recursive: true});
      await page.evaluate(x => document.documentElement.setAttribute('data-theme', x), theme);
      await page.screenshot({path: `${SHOTS}/${String(++n).padStart(2, '0')}-form-${what.replace(/\W+/g, '-')}-${theme}.png`});
    }
  }
}

/* A PRESS BEFORE lib/jobs.js IS THERE: a door that asks "where?" is never shown as an error with nothing to choose */
async function latePart() {
  const id = await entry('it', 'casa'), at = `${mac.base}/dictionary/it/e/${encodeURIComponent(id)}`;
  const gl = page.locator('[data-dd-gloss]');
  let let_go;
  const held = new Promise(r => { let_go = r; });
  await page.route(/\/lib\/jobs\.js/, async r => { await held; await r.continue().catch(() => {}); });
  await page.goto(at, {waitUntil: 'commit'});
  // the page's own scripts wait for the deferred one: the press is parseh.js's, as a built reader's is
  await seen(() => page.evaluate(() => !!(window.Parseh && Parseh.lend)), 'the page is there and lib/jobs.js is not');
  check(await page.evaluate(() => !window.ParsehJobs), 'lib/jobs.js has not come');
  const ask = () => page.evaluate(id => { window.got = null;
    Parseh.lend('/dictionary/api/gloss', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({lang: 'it', id: id, to: 'en'})})
      .then(r => r.json()).then(j => { window.got = j; }); }, id);
  await ask();
  eq(await still(() => page.evaluate(() => window.got), 'the press', {quiet: 500}), null, 'the press waits for it');
  let_go();
  await seen(async () => /choose where it runs/.test(flat(await page.locator('.pj-panel').innerText().catch(() => ''))), 'then the question is asked, with the places');
  check((await page.locator('.pj-panel button').allInnerTexts()).join().includes('Send to Linux box'), 'the Linux box among them');
  await shoot(page, 'late');
  await page.unroute(/\/lib\/jobs\.js/);
  await page.route(/\/lib\/jobs\.js/, r => r.abort());
  await page.goto(at, {waitUntil: 'commit'});
  await seen(() => page.evaluate(() => !!(window.Parseh && Parseh.lend)), 'again, and this time it never comes');
  await ask();
  await seen(() => page.evaluate(() => window.got && /load the page again/.test(window.got.error)), 'what to do is said in words', {ms: 15000});
  errors.length = 0;                          // the file refused is this part's own doing
  await page.unroute(/\/lib\/jobs\.js/);
}

/* ONE ANSWER LOST ON THE WAY (a0.8.8): the job goes on where it runs, so the page follows it to its end all the same,
   with no reload.  Real jobs, of this computer and of the Linux box; only the one answer is the test's.  LOST_ONLY=<a
   part of a case's name> runs those cases; what the page says when it does not come is printed, and after a reload. */
const WORDS_LOST = ['uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove'];
async function lostPair() {
  extra = {fake: {gloss: 0.9}, boxFake: {translate: 1.5, count: 5},
           mac: {gloss_count: []}, box: {translate: ['it-en'], gloss_count: ['fa-en']}};
  await pair(async tree => {
    await py('-c', `
import sys
sys.path[:0] = ['lib', 'tests']
import owndict, dictdoor_harness as H
from pathlib import Path
p = Path(sys.argv[1]) / 'dict' / 'it.own.wiktionary.db'
p.unlink()
w = owndict.Writer(str(p), 'it')
for x in sys.argv[2].split(','):
    w.add({'word': x, 'pos': 'noun', 'page': x, 'senses': [{'gloss': 'Il numero %s.' % x, 'examples': [{'text': 'Ne ho %s.' % x}]}]})
w.close(H._meta('it.wiktionary', 'Italian Wiktionary'))`, tree, WORDS_LOST.join(','));
  });
  extra = null;
}
async function lostPart() {
  const only = Deno.env.get('LOST_ONLY') || '', words = [...WORDS_LOST];
  const says = s => page.locator(s).first().innerText().then(flat, () => '');
  const body = () => page.locator('main, #dd, body').first().innerText().then(flat, () => '');
  // one follower: `open` its page, `press`, the answer `url` lost, and `ended` true with no reload
  async function one(name, {open, press, url, when, skip, ended, line, ms = 30000}) {
    if (only && !name.includes(only)) return;
    for (const how of WAYS) {
      await open();
      const l = await lose(page, url, how, {when, skip});
      await press();
      const begin = page.locator('[data-dd-gloss-start]');       // a pair never timed asks before it starts
      await seen(async () => { if (await begin.count()) await begin.click({timeout: 2000}).catch(() => {}); return l.lost; }, `${name}: ${named(how)}`, {ms: 30000, every: 40});
      const t0 = Date.now();
      const ok = await until(ended, name, {ms, every: 100}).then(() => true, () => false);
      check(ok, `${name}: ${named(how)}, and it is followed to its end all the same` + (ok ? '' : ': the page says "' + await line() + '"'));
      if (!ok) {
        await page.reload();
        const mended = await until(ended, name, {ms: 10000}).then(() => true, () => false);
        console.log(`      ${Math.round((Date.now() - t0) / 1000)} s after; a reload ${mended ? 'mends' : 'does not mend'} it`);
      }
      await l.off();
    }
  }
  /* the Dictionary: a word of its own each time, since a gloss is kept */
  const word = async where => {
    const id = await entry('it', words.shift());
    await page.goto(`${mac.base}/dictionary/it/e/${encodeURIComponent(id)}`);
    await page.waitForSelector('[data-dd-where] input[type=radio]');
    await page.locator('[data-dd-where] label', {hasText: where}).click();
  };
  const glossed = async () => await page.locator('[data-dd-gl]').count() >= 2;
  const press = () => page.locator('[data-dd-gloss]').click();
  const said = () => says('[data-dd-said]');
  await one('the Dictionary glossing here', {open: () => word('This computer'), press, url: '**/dictionary/api/glossed**',
    when: r => /[?&]task=/.test(r.url()), ended: glossed, line: said});
  await one('the Dictionary glossing on the Linux box', {open: () => word('Linux box'), press, url: '**/__jobs/state**',
    skip: 1, ended: glossed, line: said});
  await one('the Dictionary waiting for what the Linux box glossed', {open: () => word('Linux box'), press, url: '**/dictionary/api/glossed**', ended: glossed, line: said});
  await one('the Dictionary translating on the Linux box', {
    open: () => word('This computer'),
    press: async () => {
      const b = page.locator('[data-dd-send] button', {hasText: 'Send to Linux box'});
      await seen(async () => { if (!await b.count()) await page.locator('[data-dd-translate]').click(); return await b.count(); }, 'Translate offers the Linux box', {ms: 25000, every: 1500});
      await b.click();
    },
    url: '**/dictionary/api/follow**', ended: async () => /\(en\) Ne ho/.test(await body()), line: () => says('[data-dd-send]')});

  // an answer that REFUSES is the end, said, and the button is there again
  if (!only || 'refused'.includes(only)) {
    await word('This computer');
    const l = await lose(page, '**/dictionary/api/glossed**', '404', {when: r => /[?&]task=/.test(r.url())});
    await press();
    await seen(async () => { const b = page.locator('[data-dd-gloss-start]'); if (await b.count()) await b.click({timeout: 2000}).catch(() => {}); return l.lost; }, 'the job refused', {every: 40});
    await seen(async () => /no such thing here/.test(await said()) && await page.locator('[data-dd-gloss]').isEnabled(), 'a refusal is said, and Gloss with Parseh can be pressed again');
    await l.off();
    const at = errors.findIndex(e => /^404 .*\/dictionary\/api\/glossed\?.*&task=/.test(e));       // the refusal is this check's own: that one, and no other
    if (at >= 0) errors.splice(at, 1);
  }

  /* the Texts shelf: a text of its own each time */
  let n = 0;
  const text = where => async () => {
    await page.goto(mac.base + '/texts/');
    await page.fill('.tx-paste', `سلام دنیا ${++n}. من کتاب را خواندم ${n}. او رفت ${n}.`);
    await page.locator('.tx-row select').first().selectOption('fa');
    const w = await choice('.tx-where');
    await pick(w, where);
  };
  const go = () => page.click('.tx-go');
  const whole = async () => / (\d+) of \1 sentences glossed/.test(await says('.tx-meta'));
  await one('a text glossed here', {open: text('This computer'), press: go, url: '**/texts/api/task**', ended: whole, line: () => says('.tx-line')});
  // the first question about the text is the page's own opening; those after the job is done are the wait for the sync
  let opened = 0;
  await one('a text waiting for what the Linux box glossed', {open: async () => { opened = 0; await text('Linux box')(); }, press: go, url: '**/texts/api/text?**',
    when: () => ++opened > 1, ended: whole, line: () => says('.tx-line')});

  /* Settings -> Reading help: how common each meaning is, counted on the Linux box */
  const row = page.locator('[data-gc="fa-en"]');
  let pressed = false;
  const counted = async () => { const t = flat(await row.innerText().catch(() => '')); return pressed && /Counted on Linux box/.test(t) && !/Sent:|server error/.test(t) && await row.locator('[data-gc-do="start"]').isEnabled(); };
  const atCount = async () => {
    pressed = false;
    await page.goto(mac.base + '/settings/reading-help/#lang-fa');
    await seen(async () => /Linux box/.test(flat(await row.innerText().catch(() => ''))), 'the count offers the Linux box', {ms: 25000});
    await row.locator('label', {hasText: 'Linux box'}).click();
  };
  await one('the count of the meanings', {
    open: atCount,
    press: async () => { await row.locator('[data-gc-do="start"]').click(); await seen(async () => /Sent:/.test(await says('.gc-sent')), 'the count is sent', {every: 40}); pressed = true; },
    url: '**/lookup/api/countstate', when: r => pressed && /fa/.test(r.postData() || ''),
    ended: counted, line: () => row.innerText().then(flat, () => '')});
  await one('the count of the meanings, its first look after the press', {
    open: atCount,
    press: () => { pressed = true; return row.locator('[data-gc-do="start"]').click(); },
    url: '**/lookup/api/countstate', when: r => pressed && /fa/.test(r.postData() || ''), ended: counted, line: () => row.innerText().then(flat, () => '')});
  errors.splice(0, errors.length, ...errors.filter(e => !/^failed |^500 |unhandled|Failed to fetch/i.test(e)));       // the answers lost are this part's own
}

const PARTS_OF = {late: [pair, latePart], narration: [narrationPair, narrationPart], forms: [formsPair, formsPart],
                  builds: [othersPair, buildsPart], estimate: [othersPair, estimatePart], studio: [othersPair, studioPart], reading: [othersPair, readingPart],
                  translate: [translators('pageline.py', 'fixedline.py'), translateAwayPart], translateboth: [translators('fixedline.py', 'fixedline.py'), translateBothPart],
                  translateearly: [translators('fixedline.py', 'fixedline.py'), translateEarlyPart],
                  older: [olderPair, olderPart], olderbook: [othersPair, olderBookPart],
                  passages: [passagesPair, passagesPart],
                  dictionary: [pair, dictionaryPart], reader: [shelfPair, readerPart], player: [shelfPair, playerPart],
                  texts: [shelfPair, textsPart], add: [shelfPair, addPart], lost: [lostPair, lostPart]};
async function stop() {
  if (browser) await browser.close().catch(() => {});
  for (const i of [mac, box]) if (i) {
    const r = await i.srv.stop().catch(e => ({said: [String(e)]}));
    check(r.checkout === 'same', i.name + ' stopped, the checkout as it was: ' + (r.said || []).join('; ').slice(0, 600));
  }
  if (Deno.env.get('WHERE_LOG')) for (const i of [mac, box]) if (i) Deno.writeTextFileSync(Deno.env.get('WHERE_LOG') + '-' + i.name.slice(0, 3), i.srv.log());
  browser = mac = box = null;
}
try {
  for (const name of PART ? PART.split(',') : Object.keys(PARTS_OF)) {
    const [before, part] = PARTS_OF[name];
    await before();
    await part();
    await stop();
  }
  check(errors.length === 0, 'no page error: ' + errors.join('; '));
} catch (e) {
  if (page) console.log('  the page:', page.url(), flat(await page.locator('body').innerText().catch(() => '')).slice(0, 1500), '\n  errors:', errors.join('\n'));
  throw e;
} finally {
  await stop();
}
done();
