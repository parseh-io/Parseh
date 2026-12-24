// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/mt_seam.mjs
//      MT_SHOTS=<dir> saves the screenshots
//      PARSEH_MT_FROM=<an install's mt/ folder> also drives a REAL model it holds (Italian into English), copied
//      into the temporary tree: nothing is fetched, the folder is only read
//
// THE TRANSLATORS' SEAM AND A MACHINE'S READING IN WORDS (the after-the-second-evaluation brief, 5.1 and 5.2),
// driven on the real hub (tests/words_harness.py's tree, the Italian pack with tests/words_fixture.py's
// solo_words: `forno`, whose only sentences nobody translated; and the Italian fixture book, one chunk
// unglossed), every store in the tree and mt/ too, restarted for each part:
//
//  a) THE MADE-UP TRANSLATOR (tests/fixtures/translators/fixedline.py), registered by PARSEH_TRANSLATORS alone:
//     the computer says it serves Italian into English and nothing else; it answers through the server.  The
//     reading help shows its line under its name; the Words pair's page says the model is here; a cloze from a
//     sentence nobody translated has "Show a machine's reading" with the sentence, which shows its line marked as
//     a machine's (under the sentence; "Reading it…" and aria-busy while the translator works) and names it on the
//     ⓘ sheet beside the sentence's own credit; a page opened again asks again.  NOTHING STORED, read on disk once
//     the sync's change log has recorded the write: a cloze answered after its reading, the same sentence flagged
//     bad after it, and a meaning choice answered after it -- no file of the tree (the history, the pair's bad
//     sentences, the pack, the sync's log and outbox, the deck "Keep this one" wrote) holds the reading.  A
//     sentence a person translated has no button; a meaning choice offers it only after the answer; the setting
//     "lowest source" has its six sources and no machine's
//  b) the same IN THE APP MODE (the real one: PARSEH_APP and its key) at a phone's width
//  a2) two translators for Italian into English: the first in use whose engine fails (its bytes made up) gives way
//     to the made-up one, whose line and words are shown and whose failure is in the log; then the made-up one
//     preferred: every part of Words is its
//  c) THE MODEL NOT HERE: no button and no line in the reader; the pair's page offers it with its size (the
//     first translator's, Italian into English), its sheet the size and the room, and nothing is fetched
//  d) AN INSTALL OF BEFORE THE SEAM: mt/ as a0.3.2 to a0.7.5 left it (mt/engine/, mt/it-en/): described at the
//     same addresses, the button offered; the pair's page removes it and the button is gone
//  d2) the same install ON A DEVICE (the app mode at a phone's width): the pair's page says it is here, removes it,
//     and offers it again with its size and the room left
//  e) (PARSEH_MT_FROM) A REAL MODEL in that layout translates a chunk in the reader, and a sentence nobody
//     translated in Words, in the app mode at a phone's width
//  f) nothing went wrong: no page error, no traceback, the checkout's config/ as it was, no request outside
//
// Absences are read once the page has heard which translator reads its pair (settled), never after a sleep.  The
// hub refuses every address but this machine's, and a try at one -- swallowed or not -- fails the suite.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('MT_SHOTS') || '';
const REAL = Deno.env.get('PARSEH_MT_FROM') || '';
const HOME = Deno.env.get('HOME');
await Deno.mkdir(`${HOME}/.cache/parseh-tests-tmp`, {recursive: true});
const TMP = await Deno.makeTempDir({prefix: 'parseh-mt-seam-', dir: `${HOME}/.cache/parseh-tests-tmp`});
const td = new TextDecoder();
const FAKE = `${root}/tests/fixtures/translators/fixedline.py`;
const LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
const NAME = 'The made-up translator of the tests';
// WHAT EACH TRANSLATOR SAYS OF ITS RELIABILITY (lib/translators.py `reliability`, the owner's answers of 2026-12-11,
// workstream D): the made-up one's own line, and the first translator's sentences, which are a0.8.3's
const OWN_LINE = 'THE MADE-UP TRANSLATOR\'S OWN LINE ON ITS RELIABILITY.';
const MOZ_NAME = 'Mozilla’s translation models';
const MOZ_LINE = 'Often wrong: a small model made it, and no person checked it.';
const MOZ_CARD = 'A machine’s reading is often wrong: it is a small model’s guess, and no person checked it.';
// beside its name on the ⓘ sheet: the same long line (the owner's answer W3 of 2026-12-11: one wording, the long one)
const MOZ_CREDIT = MOZ_LINE;
const KEY = 'k'.repeat(40);
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error(`FAIL: ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
  passed++;
  console.log('  ok', m);
};
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args, env) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped', env}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }
function drain(stream, sink) {
  (async () => { const r = stream.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; sink.push(value); } })();
}
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';

// the tree: the Words harness's, the Italian pack with the sentences nobody translated, and the Italian fixture
// book in root/books with one chunk unglossed (its reader built here, addressed from the root)
const SHAPE = String.raw`
import os, shutil, subprocess, sys
from pathlib import Path
tmp = Path(sys.argv[1])
REPO = Path(os.getcwd())
sys.path[:0] = ["tests", "lib", "youtube/lib", "markdown/exlex", "markdown/app"]
import words_harness
words_harness.point(tmp)
import wordpack, words_fixture as F, texwrite
os.unlink(wordpack.path_for("it", "en"))
it = F.italian(wordpack.path_for("it", "en"), extra=F.solo_words())
it.execute("INSERT OR REPLACE INTO meta VALUES ('dict_built', '2026-11-20')")
it.commit(); it.close()
rel = "italian/mini-it"
b = tmp / "root" / "books" / rel
shutil.copytree(str(REPO / "tests/fixtures/books" / rel), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key", "source"))
texwrite.edit_chunk(str(b / "ch1.tex"), 0, {"fa": "Il cane dorme.", "tr": "", "voc": "", "en": ""})
r = subprocess.run([sys.executable, "lib/tex2html.py", "--book", str(b)], capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
climb = os.path.relpath(str(REPO), str(b / "reader")).replace(os.sep, "/") + "/"
for name in os.listdir(str(b / "reader")):
    if name.endswith(".html"):
        p = b / "reader" / name
        p.write_text(p.read_text(encoding="utf-8").replace(climb, "/"), encoding="utf-8")
print(rel)
`;
// mt/ as a Parseh before the seam left it, its bytes made up (d) or copied from a real install (e)
const OLD_MT = String.raw`
import json, os, shutil, sys
from pathlib import Path
sys.path.insert(0, "lib")
import getmt
mt, real = Path(sys.argv[1]), sys.argv[2]
if real:
    shutil.copytree(os.path.join(real, "engine"), str(mt / "engine"))
    shutil.copytree(os.path.join(real, "it-en"), str(mt / "it-en"))
    if os.path.isfile(os.path.join(real, "synonyms.en.json")):
        shutil.copy(os.path.join(real, "synonyms.en.json"), str(mt / "synonyms.en.json"))
else:
    (mt / "engine").mkdir(parents=True)
    for f in getmt.ENGINE_FILES:
        (mt / "engine" / f).write_text("// not an engine", encoding="utf-8")
    (mt / "engine" / "meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION}))
    d = mt / "it-en"
    d.mkdir()
    names = {"model": "model.iten.bin", "lex": "lex.iten.bin", "vocab": "vocab.iten.spm"}
    for n in names.values():
        (d / n).write_bytes(b"x" * 400000)
    (d / "meta.json").write_text(json.dumps({"from": "it", "to": "en", "files": names, "version": "1.0",
                                             "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE,
                                             "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}))
print(sorted(str(p.relative_to(mt)) for p in mt.rglob("*")))
`;
// the hub over the tree (tests/words_harness.py serve), its translators' mt/ the tree's
// NO NETWORK, AND A TRY AT IT FAILS THE SUITE: whatever thread asks (a page's request, a start step, a task),
// and whatever the asking code does with the refusal (a handler that swallows it, a try that passes), the hub
// writes NETWORK_ASKED into its log, which stop() reads.  Only this machine's own addresses are let through
const NETWORK_ASKED = 'PARSEH-TEST: THE NETWORK WAS ASKED';
const SERVE = String.raw`
import socket, sys
from pathlib import Path
sys.path[:0] = ["tests", "lib", "youtube/lib", "markdown/exlex", "markdown/app", "."]
tmp, port, mt = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
LOCAL = {"127.0.0.1", "localhost", "::1", "0.0.0.0", "", None}
def asked(what):
    sys.stderr.write("${NETWORK_ASKED}: %r\n" % (what,))
    sys.stderr.flush()
    return OSError("the tests' hub reaches no network: %r" % (what,))
def host_of(address):
    return address[0] if isinstance(address, tuple) else address
_connect, _connect_ex, _getaddrinfo = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo
def connect(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6) and host_of(address) not in LOCAL:
        raise asked(address)
    return _connect(self, address)
def connect_ex(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6) and host_of(address) not in LOCAL:
        raise asked(address)
    return _connect_ex(self, address)
def getaddrinfo(host, *a, **k):
    h = host.decode() if isinstance(host, bytes) else host
    if h not in LOCAL:
        raise asked(h)
    return _getaddrinfo(host, *a, **k)
socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = connect, connect_ex, getaddrinfo
import getmt, translators
getmt.MT_DIR = translators.MT_DIR = mt
getmt.ENGINE_DIR = mt + "/engine"
getmt.offered = lambda: None              # the service's list is never read
def refused(*a, **k):
    raise asked("the translation service's list of models")
getmt._records = refused
import words_harness
words_harness.serve_it(tmp, port)
`;

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const shaped = await run(PY, ['-c', SHAPE, TMP]);
if (shaped.code) throw Error('the tree could not be shaped:\n' + shaped.err + shaped.out);
const BOOK = shaped.out.trim().split('\n').pop();

let hub = null, B = '', log = [];
async function start(env, mtDir) {
  await stop();
  log = [];
  const port = freePort();
  const full = Object.assign({}, Deno.env.toObject(), env);
  hub = new Deno.Command(PY, {args: ['-c', SERVE, TMP, String(port), mtDir], cwd: root, stdout: 'piped', stderr: 'piped',
                              env: full}).spawn();
  drain(hub.stdout, log); drain(hub.stderr, log);
  B = `http://127.0.0.1:${port}`;
  const app = !!env.PARSEH_APP;
  for (const t = Date.now();;) {
    try {
      const r = await fetch(B + '/__ready', {headers: app ? {cookie: 'parseh_app_key=' + KEY} : {}});
      await r.body?.cancel();
      if (r.ok) break;
    } catch (_) {}
    if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
    await sleep(250);
  }
}
async function stop() {
  if (!hub) return;
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status;
  hub = null;
  if (log.join('').includes(NETWORK_ASKED)) throw Error('FAIL: the hub tried to reach the network:\n' + log.join(''));
  if (/Traceback/.test(log.join(''))) throw Error('FAIL: the hub printed a traceback:\n' + log.join(''));
}

const errors = [], outside = [];
// (and the browser's own line for a request made while the page is offline: the offline press of B 14 is the test's)
const KNOWN = [/Failed to load resource: the server responded with a status of 404/, /net::ERR_INTERNET_DISCONNECTED/];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
let browser, failure;
async function ctxOf(phone, app) {
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
                        userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36'}
    : {viewport: {width: 1280, height: 800}};
  const ctx = await browser.newContext(Object.assign(opts, {serviceWorkers: 'block'}));
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => { outside.push(route.request().url()); return route.abort(); });
  const mode = phone ? 'mobile' : 'browser';
  const cookies = [{name: 'parseh_mode', value: mode, url: B}];
  if (app) cookies.push({name: 'parseh_app_key', value: KEY, url: B});
  await ctx.addCookies(cookies);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, mode);
  return ctx;
}
/* EVERY TOPIC, CHOSEN (a0.8.5, dcafad7f): a study address that names a topic is saved as the pair's lasting choice
   (lib/words.js arrive(); docs/words.md, "What to study"), so a plain /study after one studies that topic still.
   What a person does to study everything again: "Every topic" in the What to study sheet, which saves this
   (lib/words.js saveChoice), asked from the pair's own page so that it goes with the page's cookies. */
async function everyTopic(ctx) {
  const page = await ctx.newPage();
  await page.goto(B + '/words/it-en/');
  const r = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', credentials: 'same-origin',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'it', gloss: 'en', changes: {study_choice: {topic: '', levels: [], only: false}}})})
    .then(r => r.status));
  await page.close();
  return r;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const studied = async page => {
  await until(async () => (await cur(page)) || await page.locator('#study-done').isVisible(), 10000, 'an exercise or the end');
  return await cur(page);
};
async function pairPage(ctx) {
  const pair = await open(ctx, '/words/it-en/', 'pair it-en');
  await pair.waitForSelector('.wd-settings');
  return pair;
}
async function setting(page, key, value) {
  await page.locator('.wd-settings summary').click();
  const row = page.locator(`.wd-settings [data-setting="${key}"]`);
  const resp = page.waitForResponse(r => r.url().endsWith('/words/api/settings') && r.request().method() === 'POST');
  await row.locator('select').selectOption(String(value));
  eq((await resp).status(), 200, `setting ${key} = ${value} saved`);
}
// THE PAGE HAS HEARD WHICH TRANSLATOR READS ITS PAIR, and has acted on it: the seam's answer (lib/mt.js
// ParsehMT.has, one promise per direction, cached) awaited from here resolves after the page's own reaction to it,
// which was attached first -- the study page's machineOffer runs with the exercise it draws, the reader's at its
// load.  A state, not a sleep: an absence read after it is the page's decision, however slow the answer was
const settled = (page, from = 'it', to = 'en') =>
  page.evaluate(([a, b]) => window.ParsehMT ? ParsehMT.has(a, b).then(d => !!d, () => false) : false, [from, to]);

// the size the reading help's own door says of Italian into English (the first translator's measured model, and
// its engine), as the pair's page says it
async function modelMB() {
  const plan = await (await fetch(B + '/lookup/api/plan', {method: 'POST', body: JSON.stringify({kind: 'model', key: 'it-en'}),
    headers: {'Content-Type': 'application/json', cookie: 'parseh_app_key=' + KEY}})).json();   // (the app mode's key)
  assert(plan.download > 30e6 && plan.measured, 'the door knows the size without asking anybody: ' + plan.download);
  // one size function for the pair's page and Settings -> Reading help (the UI review's finding 15): 10^6 bytes
  return Math.round(plan.download / 1e6) + ' MB';
}

// WHAT THE TREE KEEPS: every file of it (the word's schedule and its history, the pair's other files, the practice
// pack, the sync's change log and its outbox in config/sync, the decks "Keep this one" writes, ...), as text --
// symbolic links (root/lib) not followed
async function treeFiles() {
  const out = [];
  async function walk(d) {
    for await (const e of Deno.readDir(d)) {
      const p = `${d}/${e.name}`;
      if (e.isSymlink) continue;
      if (e.isDirectory) await walk(p);
      else out.push([p.slice(TMP.length + 1), td.decode(await Deno.readFile(p).catch(() => new Uint8Array()))]);
    }
  }
  await walk(TMP);
  return out;
}
// the sync's change log (lib/synclog.py, config/sync/log.sqlite in the tree): the last change recorded of each unit
const LOGQ = String.raw`
import json, os, sqlite3, sys
db = os.path.join(sys.argv[1], "config", "sync", "log.sqlite")
out = {}
if os.path.isfile(db):
    c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    try:
        for u in json.loads(sys.argv[2]):
            out[u] = c.execute("SELECT max(seq) FROM changes WHERE unit = ?", (u,)).fetchone()[0] or 0
    except sqlite3.OperationalError:          # the log made a moment ago, its tables not yet: nothing recorded
        pass
    c.close()
print(json.dumps(out))
`;
async function logged(units) {
  const o = await run(PY, ['-c', LOGQ, TMP, JSON.stringify(units)]);
  if (o.code) throw Error(o.err);
  const got = JSON.parse(o.out);
  return Object.fromEntries(units.map(u => [u, got[u] || 0]));
}
// NOTHING STORED (S1 5.2, and 6.3 "a machine's reading shown on one leaves nothing for the sync to carry"): once
// the sync's change log has recorded what was just written (each unit past its mark: the state the sync carries),
// no file of the tree holds the reading's line.  Each store is named and seen to hold what it should, so the scan
// cannot pass by reading nothing
async function storedNowhere(where, mark, line, holds) {
  await until(async () => { const now = await logged(Object.keys(mark)); return Object.keys(mark).every(u => now[u] > mark[u]); },
              30000, where + ': the sync\'s change log recording ' + Object.keys(mark).join(', '));
  const files = await treeFiles();
  const named = (re, what) => files.filter(([p]) => re.test(p)).map(([, t]) => t).join('\n');
  for (const [re, want, what] of holds)
    assert(named(re, what).includes(want), `${where}: ${what} holds ${JSON.stringify(want)}`);
  eq(files.filter(([, t]) => t.includes(line)).map(([p]) => p), [],
     `${where}: no file of the tree holds the reading (${files.length} read: the history, the pack, the sync's log and outbox, the decks)`);
}

// the reader: the reading help switched on, the unglossed chunk hovered, the cloud open
async function readerCloud(ctx, label) {
  const reader = await open(ctx, `/books/${BOOK}/reader/`, label);
  await reader.waitForFunction(() => typeof DICT !== 'undefined' && (DICT.ready || MT.ready || typeof ParsehMT === 'undefined'),
                               null, {timeout: 15000});
  // the reader's own answer to "which translator", then its flag (tex2html's ParsehMT.has(...).then, attached first)
  const mtReady = await reader.evaluate(() => (typeof ParsehMT === 'undefined' ? Promise.resolve() :
    ParsehMT.has(LANG.code, GLOSS.code).catch(() => null)).then(() => !!MT.ready));
  await reader.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  await reader.locator('.p1 [data-c="0"]').first().hover();
  await reader.waitForFunction(() => cloudC === 0 && !document.querySelector('#cloud').hidden);
  return {reader, mtReady};
}

// the study page's machine's reading, from the button to the ⓘ sheet
async function readMachine(st, where, want, hold, warn = OWN_LINE) {
  const go = st.locator('[data-wd-machine-go]');
  await go.waitFor({timeout: 10000});
  eq(await go.innerText(), 'Show a machine’s reading', where + ': the button says what it does');
  const r = await cur(st);
  // HOLD: the translator's answer is held back until the page has been seen working (S1 5.2, "the button shows
  // that it is working")
  let release = () => {};
  if (hold) {
    const gate = new Promise(res => { release = res; });
    await st.route(/\/mt\/api\/translate$/, async route => { await gate; await route.continue(); });
  }
  const sent = st.waitForRequest(q => q.url().endsWith('/mt/api/translate') || /\/mt\/(api\/adapter|it-en|engine)\//.test(q.url()), {timeout: 10000});
  await go.click();
  const said = await sent;
  if (said.url().endsWith('/mt/api/translate')) {
    const asked = JSON.parse(said.postData());
    eq([asked.texts, asked.from, asked.to], [[r.machine.text], 'it', 'en'],
       where + ': the sentence itself is what is asked, from the language learned into the gloss, through the server');
  }
  if (hold) {
    eq([await go.innerText(), await go.getAttribute('aria-busy'), await go.isDisabled()], ['Reading it…', 'true', true],
       where + ': while the translator works the button says so (Reading it…, aria-busy, not pressed twice)');
    eq(await st.locator('[data-wd-machine-line]').count(), 0, where + ': and no line yet');
    release();
  }
  const line = st.locator('[data-wd-machine-line]');
  await line.waitFor({timeout: 60000});
  if (hold) await st.unroute(/\/mt\/api\/translate$/);
  eq(await go.count(), 0, where + ': the line took the button\'s place');
  const text = await line.locator('bdi').innerText();
  if (want) eq(text, want, where + ': the line under the sentence is the translator\'s');
  else assert(text.trim().length > 3 && text !== r.machine.text, where + ': the line under the sentence is a reading of it: ' + text);
  eq(await line.locator('.wd-machine-tag').innerText(), 'A MACHINE’S READING', where + ': marked as a machine\'s');
  // fixes.md 24 machine-label (a0.8.3): where the reading is shown, the page says what the translator says of its
  // reliability -- its own line (workstream D, 2026-12-11), the first translator's "Often wrong ..."
  eq(await line.locator('[data-wd-machine-warn]').innerText(), warn, where + ': and what the translator says of its reliability');
  // CREDITED WHERE IT IS SHOWN (a0.8.3 phase 2, fault 12): the line names the translator that made it
  const byName = await line.locator('[data-wd-machine-by]').innerText();
  assert(/^Made by .+\.$/.test(byName) && !/a translator\.$/.test(byName), where + ': the line names its translator: ' + byName);
  // readable in both palettes (fault 9: the tag and the lines under it measured 2.5:1 on the dark card), and the
  // tag's dashed box taller than its letters (fault 11)
  for (const t of ['light', 'dark']) {
    // the palette as the page's own switch sets it (the studio's sheet reads it on <html data-app> or <body>)
    await st.evaluate(t => { document.documentElement.setAttribute('data-theme', t); document.body.setAttribute('data-theme', t); }, t);
    await st.emulateMedia({colorScheme: t});
    await sleep(300);
    const k = await st.evaluate(() => {
      // every colour as the canvas reads it (rgb, oklch, color-mix alike), the background composited from the
      // first opaque one up through the translucent ones over it, as a person sees it
      const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
      const rgba = c => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = '#000'; cv.fillStyle = c; cv.fillRect(0, 0, 1, 1);
        const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
      const lum = ([r, g, b]) => [r, g, b].map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; })
        .reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
      const on = el => {
        const layers = [];
        for (let e = el; e; e = e.parentElement) { const c = rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break; } }
        let bg = [255, 255, 255];
        for (const c of layers.reverse()) bg = bg.map((v, i) => v * (1 - c[3]) + c[i] * c[3]);
        return bg;
      };
      return ['.wd-machine-tag', '[data-wd-machine-by]', '[data-wd-machine-warn]'].map(s => {
        const el = document.querySelector('[data-wd-machine-line] ' + s);
        if (!el) return 0;
        const b = on(el), f = rgba(getComputedStyle(el).color), fg = b.map((v, i) => v * (1 - f[3]) + f[i] * f[3]);
        const [x, y] = [lum(fg), lum(b)].sort((p, q) => q - p);
        return (x + .05) / (y + .05);
      });
    });
    assert(k.every(x => x >= 4.5), `${where}, ${t}: the tag, the credit and the translator's own line read at ${k.map(x => x.toFixed(2)).join(', ')}:1 (>= 4.5)`);
  }
  await st.evaluate(() => { document.documentElement.removeAttribute('data-theme'); document.body.removeAttribute('data-theme'); });
  await st.emulateMedia({colorScheme: 'light'});
  const tag = await line.locator('.wd-machine-tag').evaluate(e => ({box: e.getBoundingClientRect().height,
    font: parseFloat(getComputedStyle(e).fontSize), disp: getComputedStyle(e).display}));
  assert(tag.disp === 'inline-block' && tag.box >= tag.font * 1.3, where + ': the tag\'s box holds its letters: ' + JSON.stringify(tag));

  // UNDER THE SENTENCE: below the line that holds it (a cloze's sentence, the meaning choice's prompt), in the exercise
  const box = await line.boundingBox(), stage = await st.locator('#study-stage').boundingBox();
  const sentence = await st.locator('#study-stage .ex-fill-typed, #study-stage .ex-fill, #study-stage .ex-prompt').first().boundingBox();
  assert(box && stage && sentence && box.y >= sentence.y + sentence.height - 1 && box.y <= stage.y + stage.height + 4,
         `${where}: under the sentence (its line ends at ${Math.round(sentence?.y + sentence?.height)}, the reading starts at ${Math.round(box?.y)}), in the exercise`);
  await st.locator('#btn-origin').click();
  const sheet = st.locator('.wd-sheet');
  await sheet.waitFor();
  const credit = await sheet.locator('[data-wd-machine-credit]').innerText();
  // no model's internal id on the sheet (fault 13: "(it-en 1)")
  assert(!/\([a-z]{2}-[a-z]{2}\b[^)]*\)/.test(credit), where + ': the sheet names no internal model id: ' + credit);
  return {r, text, credit, sheet};
}

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});

console.log('a) the made-up translator, registered by the environment alone');
await Deno.mkdir(`${TMP}/mt-a`);
await start({PARSEH_TRANSLATORS: FAKE}, `${TMP}/mt-a`);
{
  const w = await (await fetch(B + '/mt/api/which?from=it&to=en')).json();
  eq([w.translator.provider, w.translator.name, w.translator.runs, w.translator.source],
     ['fixedline', NAME, 'server', NAME], 'the computer: Italian into English is the made-up translator\'s, run on the server');
  eq((await (await fetch(B + '/mt/api/which?from=fa&to=en')).json()).translator, null, 'and nothing else is installed');
  eq((await (await fetch(B + '/mt/api/which?from=fa&to=it')).json()).translator, null, 'a direction nobody has: nothing');
  eq((await (await fetch(B + '/mt/api/which?from=it&to=it')).json()).translator, null, 'a language into itself: nothing, and the registry says so');
  const t = await fetch(B + '/mt/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({provider: 'fixedline', from: 'it', to: 'en', texts: ['Il cane dorme.', 'Ciao.']})});
  eq((await t.json()).texts, [LINE, LINE], 'the server translates with it, line by line');
  const bad = await fetch(B + '/mt/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({provider: 'mozilla', from: 'it', to: 'en', texts: ['x']})});
  eq(bad.status, 400, 'a translator that runs in the page is never run by the server');
  await bad.body?.cancel();
  const ad = await fetch(B + '/mt/api/adapter/mozilla.js');
  const adText = await ad.text();
  assert(ad.ok && /ParsehMT\.engine\(/.test(adText), 'the first translator\'s page-side adapter is served from the seam');
  const no = await fetch(B + '/mt/api/adapter/fixedline.js');
  eq(no.status, 404, 'a translator that runs on the server has none');
  await no.body?.cancel();
}
let desk = await ctxOf(false, false);
{
  const {reader, mtReady} = await readerCloud(desk, 'reader, made-up');
  assert(mtReady, 'the reader: the reading help knows a translator is here');
  const mt = reader.locator('#cloud .dmt .mtout');
  await mt.waitFor({timeout: 10000});
  eq(await mt.innerText(), LINE, 'the reader: the chunk\'s sentence read by the made-up translator');
  eq(await reader.locator('#cloud .dmt .dsrc').innerText(), NAME, 'under its own name');
  await shot(reader, 'a-reader');
  await reader.close();
}
{
  const pair = await pairPage(desk);
  const card = pair.locator('[data-wd-machine-card]');
  eq(await card.locator('[data-wd-mach-said]').getAttribute('data-mach'), 'here', 'the pair\'s page: the model is here');
  // the card is folded under its name since a0.8.5 (the UI review, D3): the learner opens "A machine's reading"
  if (!(await card.evaluate(d => d.open))) await card.locator('summary').click();
  eq(await card.evaluate(d => d.open), true, 'its summary opens it');
  assert((await card.innerText()).includes(NAME) && (await card.innerText()).includes('CC0 (a test fixture)'), 'named, with its licence');
  // a0.8.4 (the owner's question of 2026-12-12): the rule first -- made when the pack is assembled, kept in it -- then
  // the exception, a reading made here on a press where the pack has none, kept nowhere; then the help after the answer
  const how = await card.locator('[data-wd-mach-how]').innerText();
  assert(how.startsWith('A practice pack’s machine readings are made when the pack is assembled, by the translator of the computer that assembles it, and kept in the pack.')
         && /reads a sentence on this computer when you ask for it, and keeps that reading nowhere\./.test(how)
         && how.includes('After you answer, it can also translate any sentence of the exercise, a person’s translation included: “Translate it on this computer”'),
         'and it says the readings are made at assembly, a reading the pack does not carry is made when asked and kept nowhere, and the help after the answer: ' + how);
  eq(await card.locator('[data-wd-pack-machine]').getAttribute('data-wd-pack-machine'), 'none',
     'and that this pack carries none (a0.8.3: the computer\'s readings, made when a pack is assembled)');
  eq(await card.locator('[data-wd-machine-warn]').innerText(), OWN_LINE, 'and what the translator says of its reliability, in its own words (fixes.md 24, D)');
  // IT IS NO RANK OF "LOWEST SOURCE" (S1 5.2): the setting's six sources, none of them a machine's, as before
  await pair.locator('.wd-settings summary').click();
  const ranks = await pair.locator('.wd-settings [data-setting="lowest_source"] select option').evaluateAll(
    os => os.map(o => [o.value, o.textContent]));
  // (a0.8.5, own books first B6: 3, your own chunks, allows what 2 allows and is not offered; your books are used at every setting)
  eq(ranks.map(([v]) => v), ['1', '2', '4', '5', '6'], 'the sentences the door may use: the sources, no seventh');
  // fixes.md 11 (c) credits (a0.8.3): the lowest value covers every collection a person translated, not Tatoeba's alone
  eq(ranks[0][1], 'Only sentences a person translated directly', 'its first value says what it holds, not "Tatoeba’s direct translations only"');
  eq(ranks.filter(([, t]) => /machine|translator/i.test(t)), [], 'and none of them is a machine\'s reading');
  await pair.locator('.wd-settings summary').click();
  await setting(pair, 'direction', 'production');
  await shot(pair, 'a-pair');
  await pair.close();
}
// THE NEW WORD IS DRAWN (a0.8.5: seeded by the day and the pair's answers): another word of the topic, written as a
// review due far ahead with k answers behind it, moves the pair's seed until the server's own `next` names forno
async function steerTo(unit, form = null, via = null) {
  const old = '2026-01-10T09:00:00+00:00';
  const later = k => ({head: 'riva', trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
  await Deno.mkdir(`${TMP}/words/it-en/schedule`, {recursive: true});
  for (let k = 0; k < 60; k++) {
    await Deno.writeTextFile(`${TMP}/words/it-en/schedule/riva.json`, JSON.stringify(later(k)));
    // through a page of the device where one is given: the app mode answers only its own pages (its key)
    const ask = () => fetch('/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code: 'it', gloss: 'en', filter: {topic: 'noun.artifact'}})}).then(q => q.json());
    const r = via ? await via.evaluate(ask)
      : await (await fetch(B + '/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({code: 'it', gloss: 'en', filter: {topic: 'noun.artifact'}})})).json();
    if (r && r.unit === unit && (form === null || r.form === form)) return;
  }
}
{
  await steerTo('forno');
  const st = await open(desk, '/words/it-en/study?topic=noun.artifact', 'study forno');
  const r = await studied(st);
  eq([r.unit, r.form, r.machine && r.machine.when], ['forno', 1, 'now'], 'forno, a bank cloze from a sentence nobody translated');
  // THE PAGE'S ONE FUNCTION (S1 5.1): text and language in, the text and who made it out; the caller names no engine
  const got = await st.evaluate(() => ParsehMT.reading('it', 'en', 'Il forno è caldo.'));
  eq([got.text, got.by && got.by.provider, got.by && got.by.name], [LINE, 'fixedline', NAME],
     'ParsehMT.reading answers the text and who made it');
  const {credit, sheet} = await readMachine(st, 'on the computer', LINE, true);
  assert(credit.includes(NAME) && credit.includes('CC0 (a test fixture)') && /kept nowhere/.test(credit) && credit.includes(OWN_LINE)
         && !/often wrong|small model/i.test(credit),
         'the ⓘ sheet names the translator and its licence, and says what it says of its reliability: ' + credit);
  const sheetText = await sheet.innerText();
  assert(/Tatoeba #700[12]/.test(sheetText) && /CC BY 2\.0 FR/.test(sheetText), 'beside the sentence\'s own credit');
  await shot(st, 'a-origin');
  // KEEP THIS ONE: the deck gets the exercise, and nothing of the reading (the deck itself is read below)
  const kept = st.waitForResponse(q => q.url().endsWith('/words/api/keep'));
  await sheet.locator('[data-keep]').click();
  await st.locator('[data-keep-go]').click();
  const keptAnswer = await kept;
  const keptBody = keptAnswer.request().postData() || '';
  eq(keptAnswer.status(), 200, '"Keep this one" wrote the exercise into a deck');
  assert(keptBody.length > 50 && !keptBody.includes(LINE) && !/machine/i.test(keptBody), '"Keep this one" sends none of the reading');
  await until(async () => !(await st.locator('.wd-sheet').count()), 5000, 'the sheet closed');
  // OPENED AGAIN: asked for again (a mouse's drag off, so the bank is answered through the blank's cloud)
  await st.evaluate(() => { try { localStorage.setItem('parseh_exercise_drag', '0'); } catch (e) {} });
  await st.reload();
  const again = await studied(st);
  eq([again.unit, again.form], ['forno', 1], 'opened again: the same word');
  await st.locator('[data-wd-machine-go]').waitFor();
  eq(await st.locator('[data-wd-machine-line]').count(), 0, 'its reading is not there until it is asked for again');
  // OFFLINE, THE PRESS IS ANSWERED WHERE IT WAS MADE (the phase-2 review's B 14): a toast that was gone before it was
  // read left the button as if it had never been pressed; a line under it says why, and stays
  await st.context().setOffline(true);
  await st.locator('[data-wd-machine-go]').click();
  await st.locator('[data-wd-machine-failed]').waitFor({timeout: 20000});
  await sleep(6000);
  const off = await st.locator('[data-wd-machine-failed]').innerText();
  assert(/^The machine’s reading could not be made: .+/.test(off) && await st.locator('[data-wd-machine-failed]').isVisible(),
         'offline: the press is answered under the button, and the line stays: ' + off);
  eq(await st.locator('[data-wd-machine-go]').innerText(), 'Show a machine’s reading', 'offline: the button may be pressed again');
  await st.context().setOffline(false);
  await readMachine(st, 'asked again', LINE);
  eq(await st.locator('[data-wd-machine-failed]').count(), 0, 'once read, the line of the failure is gone with the button');
  await st.keyboard.press('Escape');
  await until(async () => !(await st.locator('.wd-sheet').count()), 5000, 'the sheet closed');
  // THE ANSWER, AFTER THE READING (the cloze: the reading is "now", with the sentence), by the page's own controls
  const mark = await logged(['wordprog:it-en/forno']);
  await st.locator('#study-stage .ex-blank').first().click();
  await st.waitForSelector('#study-stage .ex-cloud .ex-cloud-pick');
  const picks = st.locator('#study-stage .ex-cloud .ex-cloud-pick');
  await picks.nth((await picks.allTextContents()).map(x => x.trim()).indexOf(again.answer)).click();
  const answered = st.waitForResponse(q => q.url().endsWith('/words/api/answer'));
  await st.locator('#btn-check').click();
  const ans = await answered;
  eq(ans.status(), 200, 'the cloze answered after its reading, and written');
  assert(!(ans.request().postData() || '').includes(LINE), 'the answer sent carries none of the reading');
  await storedNowhere('a cloze answered after its reading', mark, LINE, [
    [/^words\/it-en\/schedule\/forno\.json$/, again.sentence, 'the word\'s schedule, its history'],
    [/^corpus\/it-en\.words\.db$/, 'Il forno della nonna', 'the practice pack'],
    [/^config\/sync\/log\.sqlite/, 'wordprog:it-en/forno', 'the sync\'s change log'],
    [/^exercises\//, 'forno', 'the deck "Keep this one" wrote']]);
  // A BAD SENTENCE, FLAGGED AFTER THE READING: the pair's list of bad sentences, which every device gets
  const flagged = await logged(['wordblock:it-en']);
  await st.locator('#btn-origin').click();
  await st.locator('.wd-sheet [data-bad]').waitFor();
  const blocked = st.waitForResponse(q => q.url().endsWith('/words/api/block'));
  await st.locator('.wd-sheet [data-bad]').click();
  eq((await blocked).status(), 200, 'the sentence flagged bad, after its reading');
  await storedNowhere('a sentence flagged bad after its reading', flagged, LINE, [
    [/^words\/it-en\/blocked\.json$/, again.sentence, 'the pair\'s bad sentences'],
    [/^config\/sync\/log\.sqlite/, 'wordblock:it-en', 'the sync\'s change log']]);
  await st.close();
}
// a fresh start for the rest: forno not studied, nothing flagged (the pair's settings kept)
await stop();
await Deno.remove(`${TMP}/words/it-en/schedule`, {recursive: true});
await Deno.remove(`${TMP}/words/it-en/blocked.json`);
await desk.close();
await start({PARSEH_TRANSLATORS: FAKE}, `${TMP}/mt-a`);
desk = await ctxOf(false, false);
{
  // A SENTENCE A PERSON TRANSLATED: no button, in any of the first exercises
  eq(await everyTopic(desk), 200, 'every topic chosen again (the topic opened above was kept as the choice)');
  const st = await open(desk, '/words/it-en/study', 'study translated');
  let looked = 0;
  for (let i = 0; i < 8 && looked < 3; i++) {
    const r = await studied(st);
    if (!r) break;
    if (!/^solo:/.test(r.sentence || '')) {
      await settled(st);
      eq([r.machine, await st.locator('[data-wd-machine-go]').count()], [null, 0],
         `${r.unit} (form ${r.form}, ${r.sentence || 'the word alone'}): no machine's reading`);
      looked++;
    }
    const seq = await st.evaluate(() => ParsehWords.study.seq());
    await st.locator('#btn-skip').click();
    await until(async () => (await st.evaluate(() => ParsehWords.study.seq())) > seq, 5000, 'the next exercise');
  }
  eq(looked, 3, 'three exercises from sentences people translated were looked at');
  await st.close();
}
{
  // THE MEANING CHOICE: the reading would give the answer away, so it is offered after the answer
  const pair = await pairPage(desk);
  await setting(pair, 'direction', 'comprehension');
  await pair.close();
  // the new word is drawn (a0.8.5): steered to forno asked by its meaning, as above
  await steerTo('forno', 5);
  const st = await open(desk, '/words/it-en/study?topic=noun.artifact', 'meaning choice');
  const r = await studied(st);
  eq([r.unit, r.form, r.machine && r.machine.when], ['forno', 5, 'after'], 'forno, a meaning choice');
  assert(await settled(st), 'the page has heard that a translator reads Italian into English');
  eq(await st.locator('[data-wd-machine-go]').count(), 0, 'no button before the answer');
  // A WRONG ANSWER, checked by the page's own buttons: the reading is offered, and the answer is written only when
  // the learner moves on -- after the reading
  await st.locator('#study-stage .ex-option:not([data-correct="1"])').first().click();
  await st.locator('#btn-check').click();
  await readMachine(st, 'after the meaning choice', LINE);
  await st.keyboard.press('Escape');
  await until(async () => !(await st.locator('.wd-sheet').count()), 5000, 'the sheet closed');
  await shot(st, 'a-after-choice');
  const mark = await logged(['wordprog:it-en/forno']);
  const answered = st.waitForResponse(q => q.url().endsWith('/words/api/answer'));
  await st.locator('#btn-next').click();
  const ans = await answered;
  const ansBody = ans.request().postData() || '';
  eq(ans.status(), 200, 'the meaning choice\'s answer written after its reading');
  assert(ansBody.includes('forno') && /"wrong"/.test(ansBody) && !ansBody.includes(LINE), 'the answer written carries none of the reading');
  await storedNowhere('a meaning choice answered after its reading', mark, LINE, [
    [/^words\/it-en\/schedule\/forno\.json$/, r.sentence, 'the word\'s schedule, its history'],
    [/^config\/sync\/log\.sqlite/, 'wordprog:it-en/forno', 'the sync\'s change log']]);
  await st.close();
  const back = await pairPage(desk);
  await setting(back, 'direction', 'production');
  await back.close();
}
await desk.close();

console.log('b) the same in the app mode, at a phone\'s width');
// a device that has not studied forno yet: the schedules of a) cleared (the pair's settings kept)
for await (const e of Deno.readDir(`${TMP}/words`)) if (e.isDirectory)
  await Deno.remove(`${TMP}/words/${e.name}/schedule`, {recursive: true}).catch(() => {});
await start({PARSEH_TRANSLATORS: FAKE, PARSEH_APP: 'android', PARSEH_APP_KEY: KEY}, `${TMP}/mt-a`);
{
  const phone = await ctxOf(true, true);
  const pair = await pairPage(phone);
  assert(await pair.evaluate(() => document.documentElement.hasAttribute('data-app')), 'the app mode: the page knows it');
  eq(await pair.locator('[data-wd-mach-said]').getAttribute('data-mach'), 'here', 'the pair\'s page on the device: the model is here');
  // the card folds on a phone (the UI review's finding 17): a tap opens it, and its words are then read
  eq(await pair.locator('details[data-wd-machine-card]').evaluate(d => d.open), false, 'folded at a phone\'s width');
  await pair.locator('details[data-wd-machine-card] > summary').tap();
  assert(/on this device when you ask/.test(await pair.locator('[data-wd-machine-card]').innerText()), 'made on this device, it says');
  eq(await pair.evaluate(() => document.scrollingElement.scrollWidth - innerWidth), 0, 'nothing sideways');
  await shot(pair, 'b-pair-phone');
  // the new word is drawn (a0.8.5): steered to forno's bank cloze, as above, through the device's own page
  await steerTo('forno', 1, pair);
  await pair.close();
  const st = await open(phone, '/words/it-en/study?topic=noun.artifact', 'study forno, app');
  const r = await studied(st);
  eq([r.unit, r.form], ['forno', 1], 'forno, a bank cloze');
  const go = await st.locator('[data-wd-machine-go]').boundingBox().catch(() => null) ||
             (await st.locator('[data-wd-machine-go]').waitFor(), await st.locator('[data-wd-machine-go]').boundingBox());
  assert(go.height >= 47, 'the button is a finger high: ' + go.height);
  const {credit} = await readMachine(st, 'in the app at 390px', LINE);
  assert(credit.includes(NAME) && /this device/.test(credit), 'the ⓘ sheet names it, made on this device');
  eq(await st.evaluate(() => document.scrollingElement.scrollWidth - innerWidth), 0, 'nothing sideways');
  await shot(st, 'b-origin-phone');
  await st.close();
  await phone.close();
}

console.log('a2) two translators for Italian into English, the made-up one preferred: every part of Words is its');
// the first translator's install (its bytes made up: its adapter never runs here) and the made-up one registered;
// mt/translators.json prefers the made-up one for the direction (lib/translators.py prefer)
await Deno.mkdir(`${TMP}/mt-a2`);
{
  const o = await run(PY, ['-c', OLD_MT, `${TMP}/mt-a2`, '']);
  if (o.code) throw Error(o.err);
}
// forno not studied yet, as in b): its first exercise is the bank cloze, read with the sentence
for await (const e of Deno.readDir(`${TMP}/words`)) if (e.isDirectory)
  await Deno.remove(`${TMP}/words/${e.name}/schedule`, {recursive: true}).catch(() => {});
for (const preferred of [false, true]) {
  if (preferred) await Deno.writeTextFile(`${TMP}/mt-a2/translators.json`, JSON.stringify({prefer: {'it-en': 'fixedline'}}));
  await start({PARSEH_TRANSLATORS: FAKE}, `${TMP}/mt-a2`);
  const who = preferred ? 'preferred' : 'not preferred';
  const w = (await (await fetch(B + '/mt/api/which?from=it&to=en')).json()).translator;
  eq(w.provider, preferred ? 'fixedline' : 'mozilla', `${who}: the computer names the ${preferred ? 'preferred' : 'first'} translator`);
  const ctx = await ctxOf(false, false);
  const pair = await pairPage(ctx);
  const card = pair.locator('[data-wd-machine-card]');
  eq(await card.locator('[data-wd-mach-said]').getAttribute('data-mach'), 'here', `${who}: the pair's page, the model is here`);
  // folded under its name since a0.8.5 (the UI review, D3), as above: opened before it is read
  if (!(await card.evaluate(d => d.open))) await card.locator('summary').click();
  const cardText = await card.innerText();
  assert(cardText.includes(preferred ? NAME : MOZ_NAME) && !cardText.includes(preferred ? MOZ_NAME : NAME),
         `${who}: the pair's card names ${preferred ? 'the made-up' : 'the first'} translator alone`);
  eq(await card.locator('[data-wd-machine-warn]').innerText(), preferred ? OWN_LINE : MOZ_CARD,
     `${who}: and says what that translator says of its reliability`);
  await pair.close();
  if (preferred) {
    // the button, the line, its warning and the ⓘ sheet: the preferred translator's (the first one's adapter, its
    // bytes made up, is never loaded: the request goes to the server, which the made-up one runs on)
    await steerTo('forno');   // the new word is drawn (a0.8.5): steered, as above
    const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'study forno, preferred');
    eq((await studied(st)).unit, 'forno', 'forno');
    const {credit} = await readMachine(st, 'preferred', LINE);
    assert(credit.includes(NAME) && credit.includes(OWN_LINE) && !credit.includes(MOZ_NAME) && !credit.includes(MOZ_CREDIT),
           'the ⓘ sheet names the preferred translator and its own line: ' + credit);
    await st.keyboard.press('Escape');
    await st.close();
  } else {
    // A TRANSLATOR THAT FAILS GIVES WAY (a0.8.3, more translators 5.1): the first translator is in use, and its
    // engine -- bytes made up -- cannot start; the next installed one makes the line, the credit names that one, and
    // the failure is in this run's log, without the sentence
    await steerTo('forno');   // the new word is drawn (a0.8.5): steered, as above
    const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'study forno, the first fails');
    const r = await studied(st);
    eq(r.unit, 'forno', 'forno');
    const go = st.locator('[data-wd-machine-go]');
    await go.waitFor({timeout: 10000});
    await go.click();
    const line = st.locator('[data-wd-machine-line]');
    await line.waitFor({timeout: 60000});
    eq(await line.locator('bdi').innerText(), LINE, 'the first fails: the next installed translator makes the line');
    eq(await line.locator('[data-wd-machine-warn]').innerText(), OWN_LINE, 'and its own words on its reliability are said');
    const logged = log.join('');
    assert(/\[translators\] mozilla failed on it-en: /.test(logged), 'the failure is in this run\'s log');
    assert(!logged.includes(r.machine.text), 'and the sentence is not');
    await st.close();
  }
  await ctx.close();
}

console.log('c) the model not here: nothing offered on the exercise, the pair\'s page offers it with its size');
await start({PARSEH_TRANSLATORS: FAKE, PARSEH_FIXEDLINE_ABSENT: '1'}, `${TMP}/mt-a`);
{
  const ctx = await ctxOf(false, false);
  const w = await (await fetch(B + '/mt/api/which?from=it&to=en')).json();
  eq(w.translator, null, 'the computer: nothing translates Italian into English here');
  const {reader, mtReady} = await readerCloud(ctx, 'reader, none');
  assert(!mtReady, 'the reader knows no translator, having heard the computer\'s answer');
  eq(await reader.locator('#cloud .dmt').count(), 0, 'and draws no machine\'s reading');
  await reader.close();
  const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'study forno, none');
  const r = await studied(st);
  eq([r.unit, !!r.machine], ['forno', true], 'forno, from a sentence nobody translated');
  eq(await settled(st), false, 'the page has heard that nothing here translates Italian into English');
  eq(await st.locator('[data-wd-machine-go]').count(), 0, 'no model: no button');
  await st.close();
  const pair = await pairPage(ctx);
  eq(await pair.locator('[data-wd-mach-said]').getAttribute('data-mach'), 'none', 'the pair\'s page: not here');
  // folded under its name since a0.8.5 (the UI review, D3), as above: opened before it is read
  {
    const card = pair.locator('[data-wd-machine-card]');
    if (!(await card.evaluate(d => d.open))) await card.locator('summary').click();
  }
  const get = pair.locator('[data-wd-mach-get]');
  // the size the reading help's own door says (the first translator's measured Italian model, and its engine)
  const mb = await modelMB();
  eq(await get.innerText(), 'Get the translation model · ' + mb + '…', 'offered with its size');
  await get.click();
  const sheet = pair.locator('.wd-sheet');
  await sheet.locator('[data-dl]').waitFor();
  eq(await sheet.locator('[data-dl]').innerText(), mb, 'its sheet says the size first');
  assert(await sheet.locator('[data-room]').count() === 1, 'and the room left');
  await shot(pair, 'c-get-sheet');
  await sheet.getByText('Cancel', {exact: true}).click();
  await pair.close();
  await ctx.close();
}

console.log('d) an install of before the seam: found where it was, removed from the pair\'s page');
await Deno.mkdir(`${TMP}/mt-d`);
{
  const o = await run(PY, ['-c', OLD_MT, `${TMP}/mt-d`, '']);
  if (o.code) throw Error(o.err);
}
await start({}, `${TMP}/mt-d`);
{
  const w = (await (await fetch(B + '/mt/api/which?from=it&to=en')).json()).translator;
  eq([w.provider, w.runs, w.files, w.script, w.model], ['mozilla', 'page', {model: '/mt/it-en/', engine: '/mt/engine/'},
     '/mt/api/adapter/mozilla.js', 'it-en 1.0'], 'described at the addresses mt/ has always had');
  eq([w.reliability, w.reliability_card, w.reliability_credit], [MOZ_LINE, MOZ_CARD, MOZ_CREDIT],
     'its descriptor carries what it says of its reliability');
  const ctx = await ctxOf(false, false);
  await steerTo('forno');   // the new word is drawn (a0.8.5): steered, as above
  const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'study forno, old install');
  eq((await studied(st)).unit, 'forno', 'forno');
  await st.locator('[data-wd-machine-go]').waitFor();
  eq([await st.locator('[data-wd-machine-go]').count(), await st.locator('[data-wd-machine-go]').innerText()],
     [1, 'Show a machine’s reading'], 'the button is offered: the model is installed');
  await st.close();
  const pair = await pairPage(ctx);
  eq(await pair.locator('[data-wd-mach-said]').getAttribute('data-mach'), 'here', 'the pair\'s page: here');
  // folded under its name since a0.8.5 (the UI review, D3), as above: opened before it is read
  {
    const card = pair.locator('[data-wd-machine-card]');
    if (!(await card.evaluate(d => d.open))) await card.locator('summary').click();
  }
  assert(/\(\d+\s[KM]B\)/.test(await pair.locator('[data-wd-mach-said]').innerText()), 'with its size');
  eq(await pair.locator('[data-wd-machine-card] [data-wd-machine-warn]').innerText(), MOZ_CARD,
     'the first translator\'s card says what a0.8.3 said, now in its own words');
  await pair.locator('[data-wd-mach-drop]').click();
  await pair.locator('[data-wd-mach-drop-go]').click();
  await until(async () => (await pair.locator('[data-wd-mach-said]').getAttribute('data-mach').catch(() => '')) === 'none', 10000, 'removed');
  eq(await pair.locator('[data-wd-mach-get]').innerText(), 'Get the translation model · ' + await modelMB() + '…',
     'removed: the page offers to get it again, with its size');
  await pair.close();
  eq([await Deno.stat(`${TMP}/mt-d/it-en`).then(() => true, () => false), await Deno.stat(`${TMP}/mt-d/engine`).then(() => true, () => false)],
     [false, true], 'the pair\'s folder is gone, the engine stays');
  const st2 = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'study forno, removed');
  eq((await studied(st2)).unit, 'forno', 'forno again');
  eq(await settled(st2), false, 'the page has heard that nothing translates Italian into English any more');
  eq(await st2.locator('[data-wd-machine-go]').count(), 0, 'and the button is gone');
  await st2.close();
  await ctx.close();
}

console.log('d2) the same on a device, in the app mode at a phone\'s width: here, removed, offered again with its size');
await Deno.mkdir(`${TMP}/mt-d2`);
{
  const o = await run(PY, ['-c', OLD_MT, `${TMP}/mt-d2`, '']);
  if (o.code) throw Error(o.err);
}
await start({PARSEH_APP: 'android', PARSEH_APP_KEY: KEY}, `${TMP}/mt-d2`);
{
  const phone = await ctxOf(true, true);
  const pair = await pairPage(phone);
  assert(await pair.evaluate(() => document.documentElement.hasAttribute('data-app')), 'the app mode: the page knows it');
  eq(await pair.locator('[data-wd-mach-said]').getAttribute('data-mach'), 'here', 'the device\'s pair page: the model is here');
  // the card folds on a phone (the UI review's finding 17): a tap opens it
  eq(await pair.locator('details[data-wd-machine-card]').evaluate(d => d.open), false, 'folded at a phone\'s width');
  await pair.locator('details[data-wd-machine-card] > summary').tap();
  assert(/\(\d+\s[KM]B\)/.test(await pair.locator('[data-wd-mach-said]').innerText()), 'with its size');
  await pair.locator('[data-wd-mach-drop]').click();
  await pair.locator('[data-wd-mach-drop-go]').click();
  await until(async () => (await pair.locator('[data-wd-mach-said]').getAttribute('data-mach').catch(() => '')) === 'none', 10000, 'removed on the device');
  const get = pair.locator('[data-wd-mach-get]');
  eq(await get.innerText(), 'Get the translation model · ' + await modelMB() + '…', 'removed: the device offers to get it again, with its size');
  await get.click();
  const sheet = pair.locator('.wd-sheet');
  await sheet.locator('[data-dl]').waitFor();
  assert(await sheet.locator('[data-room]').count() === 1, 'its sheet says the size and the room left on the device');
  await sheet.getByText('Cancel', {exact: true}).click();
  eq(await pair.evaluate(() => document.scrollingElement.scrollWidth - innerWidth), 0, 'nothing sideways');
  await shot(pair, 'd2-device-removed');
  await pair.close();
  await phone.close();
  eq(await Deno.stat(`${TMP}/mt-d2/it-en`).then(() => true, () => false), false, 'the device\'s model is gone');
}

if (REAL) {
  console.log('e) a real model in the layout of before the seam: the reader, and Words in the app mode at 390px');
  // where the hub serves /mt/ from, as in an install: the engine's worker is fetched from there
  const MTE = `${TMP}/root/mt`;
  await Deno.mkdir(MTE, {recursive: true});
  const o = await run(PY, ['-c', OLD_MT, MTE, REAL]);
  if (o.code) throw Error(o.err);
  await start({}, MTE);
  const ctx = await ctxOf(false, false);
  const {reader, mtReady} = await readerCloud(ctx, 'reader, real');
  assert(mtReady, 'the reader knows the model');
  const out = reader.locator('#cloud .dmt .mtout');
  await out.waitFor({timeout: 60000}).catch(async e => {
    throw Error('the reader drew no reading: ' + await reader.locator('#cloud .dmt').innerText().catch(() => '(no .dmt)')
                + ' | page errors: ' + JSON.stringify(errors.slice(-5)));
  });
  await until(async () => (await out.innerText()).trim().length > 3, 60000, 'the model\'s reading');
  const said = await out.innerText();
  assert(/dog|sleep/i.test(said), 'the chunk translated by the real model: ' + said);
  assert(/Translations models · bergamot-translator/.test(await reader.locator('#cloud .dmt .dsrc').innerText()),
         'under its source and engine, as before');
  await shot(reader, 'e-reader-real');
  await reader.close();
  await ctx.close();
  await start({PARSEH_APP: 'android', PARSEH_APP_KEY: KEY}, MTE);
  const phone = await ctxOf(true, true);
  {
    // the new word is drawn (a0.8.5): steered, as above, through a page of the device (the app's key)
    const via = await pairPage(phone);
    await steerTo('forno', null, via);
    await via.close();
  }
  const st = await open(phone, '/words/it-en/study?topic=noun.artifact', 'study forno, real, app');
  const r = await studied(st);
  eq(r.unit, 'forno', 'forno');
  const {text, credit} = await readMachine(st, 'the real model in the app at 390px', null, false, MOZ_LINE);
  assert(credit.includes(MOZ_CREDIT) && !credit.includes('Often wrong: no person checked it.'),
         'the ⓘ sheet says the one long wording: ' + credit);
  assert(/oven|cake|grandmother/i.test(text), 'read: ' + text);
  assert(/Mozilla/.test(credit), 'the ⓘ sheet names it: ' + credit);
  await shot(st, 'e-words-real-phone');
  await st.close();
  await phone.close();
} else console.log('e) skipped: PARSEH_MT_FROM names no real install');

await stop();
console.log('f) nothing went wrong');
eq(errors, [], 'no page error');
eq(outside, [], 'no request left the machine');
} catch (e) {
  failure = e;
} finally {
  await browser?.close();
  try { await stop(); } catch (e) { if (!failure) failure = e; }
  const configAfter = (await run(PY, ['-c', OWN])).out;
  if (configAfter !== configBefore && !failure) failure = Error('FAIL: the checkout\'s config/ changed');
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) { console.log(failure.message || failure); console.log(log.join('').slice(-3000)); console.log(`${passed} passed, 1 failed`); Deno.exit(1); }
console.log(`${passed} passed`);
