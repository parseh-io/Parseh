// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { gearSwitch } from './lib/gear_driver.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/mt_refusal.mjs
//      REFUSAL_SHOTS=<dir> saves the pictures of every place driven
//      REFUSAL_FROM=b starts at the side column (the reader opened, a's checks passed by): to see b red on a Parseh
//      before a0.8.4, whose cloud already fails a
//
// A TRANSLATOR THAT REFUSES FOR MEMORY, SAID WHERE IT WAS ASKED (a0.8.4,
// TODOs/PROMPT-a0.8.4-translator-refusal-in-the-reader.md).  On the owner's laptop NLLB-200 refused Persian into
// English for memory; the computer's log said why, and the reader said only "the model could not be run".
//
// Driven on the real hub (tests/words_harness.py's tree, every store in it): the Persian fixture book with its first
// chunk unglossed, and a Persian video with its one phrase unglossed.  The one translator installed is the tests'
// made-up one that runs on the server and asks the REAL memory rule before each answer with NLLB's figure
// (tests/fixtures/translators/shortline.py, lib/ct2translate.py memory_check); what this computer has free is a
// number the suite writes in a file (ct2translate.free_memory patched to read it).  Beside it the registry's own
// translators, none got: Mozilla's and quickmt can have Persian into English, NLLB too.
//
//  a) THE BOOK READER, the cloud of the unglossed chunk, 1 GB free: the rule's own sentence, read raw; the smaller
//     translators for the pair named (quickmt with its 650 MB, Mozilla's as running in the reader; NLLB not, it needs
//     as much); the link to Settings -> Reading help at the pair's translators -- and no "the model could not be run"
//  b) the same in the chunk sheet's side column (the place the owner met it)
//  c) THE VIDEO PLAYER, the cloud of the unglossed phrase: the same sentence and link
//  d) the same in the phone form (the reader and the player at 390 px)
//  e) THE LINK LANDS: the Reading help opens on Persian, at the pair English, its translators' rows in view, each
//     with the memory it needs while it works and, beside it, what is free now
//  f) 8 GB free: the rule lets it run, and the reader makes its line (the refusal was the rule's, not a fault)
//  g) IN THE APP MODE at a phone's width: the reader and the player say the sentence, the link is the device's own
//     Settings and lands at the pair's translators, the refused one's row saying its memory beside what is free
//  w) WORDS (Italian into English, the same translator): the study page's "Show a machine's reading" under forno's
//     sentence nobody translated, and, once the exercise is answered, "Translate it on this computer": each the
//     sentence, the smaller translators and the link to Settings -> Reading help at the pair's translators -- on the
//     computer, at 390 px, and in the app mode
//  h) nothing went wrong: no page error, no traceback, the checkout's config/ as it was, no request outside
//
// The hub refuses every address but this machine's, and a try at one fails the suite.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('REFUSAL_SHOTS') || '';
const HOME = Deno.env.get('HOME');
await Deno.mkdir(`${HOME}/.cache/parseh-tests-tmp`, {recursive: true});
const TMP = await Deno.makeTempDir({prefix: 'parseh-mt-refusal-', dir: `${HOME}/.cache/parseh-tests-tmp`});
const td = new TextDecoder();
const FIX = `${root}/tests/fixtures/translators`;
const NAME = 'The made-up translator that needs much memory';
const LINE = 'THE LINE OF THE MADE-UP TRANSLATOR THAT NEEDS MUCH MEMORY';
const SAID = NAME + ' needs about 2.9 GB of memory while it works, and this computer has 1.0 GB free now. Close a ' +
             'program or two and ask again, or use another translator for this pair.';
const NEXT = 'Other translators for this pair: Mozilla’s translation models, which runs inside the reader itself; ' +
             'quickmt, which needs about 650 MB while it works. Settings → Reading help offers them, with their ' +
             'download sizes.';
const KEY = 'k'.repeat(40);
const FROM = Deno.env.get('REFUSAL_FROM') || 'a';
const FREE = `${TMP}/free-memory`;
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

// the tree: the Words harness's, the Persian fixture book with its first chunk unglossed, a Persian video with its
// one phrase unglossed
const SHAPE = String.raw`
import json, os, shutil, subprocess, sys
from pathlib import Path
tmp = Path(sys.argv[1])
REPO = Path(os.getcwd())
sys.path[:0] = ["tests", "lib", "youtube/lib", "markdown/exlex", "markdown/app"]
import words_harness
words_harness.point(tmp)
import texwrite
# the Italian pack with forno, whose only sentences nobody translated (tests/mt_choice.mjs's tree)
import wordpack, words_fixture as F
os.unlink(wordpack.path_for("it", "en"))
it = F.italian(wordpack.path_for("it", "en"), extra=F.solo_words())
it.execute("INSERT OR REPLACE INTO meta VALUES ('dict_built', '2026-11-20')")
it.commit(); it.close()
rel = "persian/mini-fa"
b = tmp / "root" / "books" / rel
shutil.copytree(str(REPO / "tests/fixtures/books" / rel), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key", "source"))
texwrite.edit_chunk(str(b / "ch1.tex"), 0, {"fa": "سگ می‌خوابد.", "tr": "", "voc": "", "en": ""})
r = subprocess.run([sys.executable, "lib/tex2html.py", "--book", str(b)], capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
climb = os.path.relpath(str(REPO), str(b / "reader")).replace(os.sep, "/") + "/"
for name in os.listdir(str(b / "reader")):
    if name.endswith(".html"):
        p = b / "reader" / name
        p.write_text(p.read_text(encoding="utf-8").replace(climb, "/"), encoding="utf-8")
v = tmp / "root" / "youtube" / "videos" / "persian" / "fa-refusal-a1b2c3"
v.mkdir(parents=True)
(v / "video.json").write_text(json.dumps({"id": "fa-refusal-a1b2c3", "url": "", "title": "سگ",
    "title_native": "سگ", "channel": "", "language": "fa", "gloss": "en", "duration": "0:10"}), encoding="utf-8")
(v / "annotations.json").write_text(json.dumps({"video": "fa-refusal-a1b2c3", "language": "fa", "segments": [
    {"start": 0, "text": "سگ می‌خوابد.", "chunks": [{"fa": "سگ می‌خوابد."}]}]}), encoding="utf-8")
(v / "media.mp4").write_bytes(b"not a film")
print(rel)
`;
const NETWORK_ASKED = 'PARSEH-TEST: THE NETWORK WAS ASKED';
const SERVE = String.raw`
import socket, sys
from pathlib import Path
sys.path[:0] = ["tests", "lib", "youtube/lib", "markdown/exlex", "markdown/app", "."]
tmp, port, mt, free = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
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
import getmt, translators, ct2translate
getmt.MT_DIR = translators.MT_DIR = mt
getmt.ENGINE_DIR = mt + "/engine"
getmt.offered = lambda: None              # the service's list is never read
def refused(*a, **k):
    raise asked("the translation service's list of models")
getmt._records = refused
# THE MEMORY THIS COMPUTER SAYS IT HAS FREE: the number of bytes in the suite's file, read at each ask
def free_memory():
    return int(Path(free).read_text().strip())
ct2translate.free_memory = free_memory
import words_harness
words_harness.serve_it(tmp, port)
`;

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const shaped = await run(PY, ['-c', SHAPE, TMP]);
if (shaped.code) throw Error('the tree could not be shaped:\n' + shaped.err + shaped.out);
const BOOK = shaped.out.trim().split('\n').pop();
await Deno.mkdir(`${TMP}/mt`, {recursive: true});
const setFree = bytes => Deno.writeTextFile(FREE, String(bytes));
await setFree(1_000_000_000);

let hub = null, B = '', log = [];
async function start(env) {
  await stop();
  log = [];
  const port = freePort();
  hub = new Deno.Command(PY, {args: ['-c', SERVE, TMP, String(port), `${TMP}/mt`, FREE], cwd: root, stdout: 'piped',
                              stderr: 'piped',
                              env: Object.assign({}, Deno.env.toObject(), {PARSEH_TRANSLATORS: `${FIX}/shortline.py`}, env)}).spawn();
  drain(hub.stdout, log); drain(hub.stderr, log);
  B = `http://127.0.0.1:${port}`;
  for (const t = Date.now();;) {
    try {
      const r = await fetch(B + '/__ready', {headers: env.PARSEH_APP ? {cookie: 'parseh_app_key=' + KEY} : {}});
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
const KNOWN = [/Failed to load resource: the server responded with a status of (404|502)/,
               // the film of the video is a few bytes no browser plays
               /media\.mp4|MEDIA_ERR|NotSupportedError|no supported source/i];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  // the translator's refusal is a 502 of /mt/api/translate, which is what is driven here
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404 && !/media\.mp4|\/mt\/api\/translate$/.test(r.url())) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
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
    : {viewport: {width: 1280, height: 900}};
  const ctx = await browser.newContext(Object.assign(opts, {serviceWorkers: 'block'}));
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => { outside.push(route.request().url()); return route.abort(); });
  const mode = phone ? 'mobile' : 'browser';
  const cookies = [{name: 'parseh_mode', value: mode, url: B}];
  if (app) cookies.push({name: 'parseh_app_key', value: KEY, url: B});
  await ctx.addCookies(cookies);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, mode);
  return ctx;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}

// what a failed machine's reading says, read raw: its sentence, its next step, the link -- read in one step from a
// node that is whole (a cloud is drawn again when its lookup comes back: a node read in two steps may be two nodes)
async function failed(page, scope) {
  const h = await page.waitForFunction(scope => {
    for (const d of document.querySelectorAll(scope.split(',').map(x => x.trim() + ' [data-mt-failed]').join(','))) {
      const k = d.getAttribute('data-mt-failed');
      if (k !== 'memory' && /of memory while it works/.test(d.textContent)) continue;     // the rest still to come
      return {kind: k, why: (d.querySelector('.mtwhy') || {}).textContent || '',
              next: ((d.querySelector('.mtnext') || {}).textContent || '').trim(),
              href: (d.querySelector('a[data-mt-settings]') || {getAttribute: () => ''}).getAttribute('href') || '',
              smaller: (d.querySelector('[data-mt-smaller]') || {getAttribute: () => ''}).getAttribute('data-mt-smaller') || '',
              all: d.textContent};
    }
    return null;
  }, scope, {timeout: 20000}).catch(async () => {
    // what it said instead, read raw (a Parseh before a0.8.4: "the model could not be run")
    const said = await page.locator(scope === 'body' ? '#cloud, #chside, .m-dsheet' : scope).evaluateAll(
      els => els.map(e => e.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean).join(' | ')).catch(() => '');
    throw Error(`FAIL: no refusal drawn in ${scope}; it says: ${said}`);
  });
  return h.jsonValue();
}
async function says(where, f, href, next = NEXT, smaller = 'mozilla quickmt') {
  eq(f.why, SAID, `${where}: the translator's own sentence, the rule's figures in it`);
  eq(f.kind, 'memory', `${where}: known as a refusal for memory`);
  eq(f.next, next, `${where}: the smaller translators for the pair named, NLLB not (it needs as much)`);
  eq(f.smaller, smaller, `${where}: those not got here, in the registry's order`);
  eq(f.href, href, `${where}: the link to the pair's translators in Settings → Reading help`);
  assert(!/could not be run/.test(f.all), `${where}: no "the model could not be run"`);
}

// WORDS: forno's exercise, its machine's reading pressed, then the exercise answered and "Translate it on …" pressed
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const press = (page, loc, phone) => phone ? loc.tap() : loc.click();
async function answer(page, r, phone) {
  // a wrong answer: the help after the answer comes either way
  if (r.form === 5) await press(page, page.locator('#study-stage .ex-option[data-correct="0"]').first(), phone);
  else if (r.form === 2) await page.locator('#study-stage .ex-typed-input').fill('zzz');
  else if (r.form === 1) await press(page, page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button').first(), phone);
  await press(page, page.locator('#btn-check'), phone);
  await until(() => page.locator('#study-result').textContent().then(t => /^(Not quite|One letter off|Right)/.test(t)).catch(() => false),
              8000, 'the verdict');
}
async function wordsRefusal(ctx, label, phone, href, next, smaller) {
  for await (const e of Deno.readDir(`${TMP}/words`)) if (e.isDirectory)
    await Deno.remove(`${TMP}/words/${e.name}/schedule`, {recursive: true}).catch(() => {});
  /* THE NEW WORD IS DRAWN (a0.8.5, 9e52b58f: seeded by the day and the pair's answers), so the topic's first new word
     is no longer forno every time.  As tests/mt_choice.mjs does (64fb2958): another word of the topic, written as a
     review due far ahead with k answers behind it, moves the pair's seed until the server's own `next` names forno */
  const old = '2026-01-10T09:00:00+00:00';
  const later = k => ({head: 'riva', trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
  await Deno.mkdir(`${TMP}/words/it-en/schedule`, {recursive: true});
  for (let k = 0; k < 60; k++) {
    await Deno.writeTextFile(`${TMP}/words/it-en/schedule/riva.json`, JSON.stringify(later(k)));
    // asked through the context, with its cookies: the app's server answers only its own key
    const n = await (await ctx.request.post(B + '/words/api/next',
      {data: {code: 'it', gloss: 'en', filter: {topic: 'noun.artifact'}}})).json();
    if (n && n.unit === 'forno') break;
  }
  const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', label);
  await until(async () => (await cur(st)) || await st.locator('#study-done').isVisible(), 10000, 'an exercise');
  const r = await cur(st);
  eq(r && r.unit, 'forno', `${label}: forno, from a sentence nobody translated`);
  // offered with the sentence in a cloze, after the answer in the meaning choice (r.machine.when)
  const go = st.locator('[data-wd-machine-go]');
  let done = false;
  if (!(await go.waitFor({timeout: 4000}).then(() => true, () => false))) {
    eq(r.machine && r.machine.when, 'after', `${label}: no button before the answer, as the meaning choice has it`);
    await answer(st, r, phone);
    done = true;
    await go.waitFor({timeout: 10000});
  }
  await press(st, go, phone);
  await says(`${label}: Show a machine's reading`, await failed(st, '[data-wd-machine-failed]'), href, next, smaller);
  await shot(st, `w-machine-${label.replace(/\W+/g, '-')}`);
  if (!done) await answer(st, r, phone);
  const here = st.locator('[data-wd-live-go="here"]');
  await here.waitFor({timeout: 15000});
  await press(st, here, phone);
  await says(`${label}: after the answer, Translate it on this ${phone && href.startsWith('/m/') ? 'device' : 'computer'}`,
             await failed(st, '[data-wd-live-failed]'), href, next, smaller);
  await shot(st, `w-after-${label.replace(/\W+/g, '-')}`);
  await st.close();
}

// the reader: the reading help on, the unglossed chunk's cloud
async function readerCloud(ctx, label, phone) {
  const reader = await open(ctx, `/books/${BOOK}/reader/`, label);
  await reader.waitForFunction(() => typeof DICT !== 'undefined' && typeof ParsehMT !== 'undefined', null, {timeout: 15000});
  await reader.evaluate(() => ParsehMT.has(LANG.code, GLOSS.code).catch(() => null));
  await reader.waitForFunction(() => MT.ready, null, {timeout: 10000});
  await reader.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  const c = reader.locator('.p1 [data-c="0"]').first();
  if (!phone) {
    await c.hover();
    await reader.waitForFunction(() => cloudC === 0 && !document.querySelector('#cloud').hidden);
    return reader;
  }
  // a finger: the tap opens the cloud (or the sheet at once), and the cloud's dictionary button its sheet
  // (lib/mobilereader.js), where the reading help is drawn
  if (await reader.$('.pf-bar')) await reader.locator('.pf-stay').tap();
  await c.evaluate(e => e.scrollIntoView({block: 'center'}));
  await c.tap();
  await reader.waitForFunction(() => !document.getElementById('cloud').hidden || !!document.querySelector('.m-dsheet'),
                               null, {timeout: 10000});
  if (!(await reader.$('.m-dsheet')) && await reader.locator('#cloud .mkdict').count())
    await reader.locator('#cloud .mkdict').first().tap();
  await reader.waitForSelector('.m-dsheet .dmt, #cloud .dmt', {timeout: 15000}).catch(async () => {
    throw Error('FAIL: no reading help opened at 390 px; the page has: ' + await reader.evaluate(() => JSON.stringify({
      cloud: document.getElementById('cloud').hidden ? '(hidden)' : document.getElementById('cloud').innerText.slice(0, 300),
      sheet: (document.querySelector('.m-dsheet') || {}).innerHTML?.slice(0, 600), mkdict: document.querySelectorAll('.mkdict').length,
      hover: document.body.classList.contains('hovermode'), dict: DICT.on})));
  });
  return reader;
}
// the video player: its reading help on, the unglossed phrase's cloud
async function playerCloud(ctx, label, phone) {
  const p = await open(ctx, '/youtube/v/fa-refusal-a1b2c3/', label);
  await p.waitForFunction(() => window.ParsehPlayer && document.querySelectorAll('#segs .seg').length === 1, null, {timeout: 20000});
  await p.evaluate(() => ParsehMT.has('fa', 'en').catch(() => null));
  if (phone) {
    // on a phone the switch is in the ⚙ sheet (lib/pagesettings.js), pressed as a finger presses it
    p.touch = true;
    await gearSwitch(p, 'dict', true);
  } else {
    await until(async () => !(await p.locator('#dictmode').isHidden()), 10000, 'the reading help\'s switch offered');
    if (!(await p.locator('#dictmode').evaluate(b => b.classList.contains('on')))) await p.locator('#dictmode').click();
  }
  eq(await p.locator('#dictmode').evaluate(b => b.classList.contains('on')), true, label + ': the reading help on');
  const phrase = p.locator('#segs .seg .fa [data-c], #segs .seg .fa .w, #segs .seg .fa span').first();
  if (!phone) { await phrase.hover(); return p; }
  await phrase.tap();
  await p.waitForSelector('#cloud:not([hidden]), .m-dsheet', {timeout: 10000}).catch(async () => {
    throw Error('FAIL: nothing opened on the tap at 390 px; the page has: ' + await p.evaluate(() => JSON.stringify({
      tapped: (document.querySelector('#segs .seg .fa') || {}).innerHTML?.slice(0, 300),
      cloud: !!document.getElementById('cloud'), sheets: [...document.querySelectorAll('[class*=sheet]')].map(e => e.className).slice(0, 8)})));
  });
  if (await p.locator('#cloud .mkdict').count()) await p.locator('#cloud .mkdict').first().tap();
  return p;
}

try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined});
  await start({});
  const DESK_HREF = '/settings/reading-help/#translators-fa-en';

  console.log('a) the book reader\'s cloud, 1 GB free');
  const desk = await ctxOf(false, false);
  let reader = await readerCloud(desk, 'reader');
  if (FROM === 'a') {
  await says('the reader\'s cloud', await failed(reader, '#cloud'), DESK_HREF);
  // the cloud is drawn again when its lookup comes back: the picture once it is whole again, the next step in it
  await reader.waitForFunction(() => { const d = document.querySelector('#cloud [data-mt-failed]');
    return d && d.getAttribute('data-mt-failed') === 'memory' && d.querySelector('.mtnext'); });
  await sleep(300);
  await says('the reader\'s cloud, drawn again', await failed(reader, '#cloud'), DESK_HREF);
  await shot(reader, 'a-reader-cloud');
  assert(/\[translators\] shortline failed on fa-en: The made-up translator that needs much memory needs about 2\.9 GB/.test(log.join('')),
         'the computer\'s log says it too, as on the laptop');

  // what the computer answers the page, read raw: the sentence alone, and the facts beside it (serve.py)
  const raw = await reader.evaluate(() => fetch('/mt/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({provider: 'shortline', from: 'fa', to: 'en', texts: ['سگ می‌خوابد.']})}).then(r => r.json().then(j => [r.status, j])));
  eq(raw, [502, {ok: false, error: SAID, refusal: {kind: 'memory', need: 2_856_000_000, free: 1_000_000_000}}],
     'POST /mt/api/translate: the sentence alone, its facts beside it');
  }
  console.log('b) the chunk sheet\'s side column');
  await reader.evaluate(() => {
    closeCloud();
    const row = document.querySelector('.pass.p2 .row[data-c="0"]') || document.querySelector('.pass.p2 .row[data-c]');
    openChunk(+row.dataset.c, row);
    sideShow(true);
  });
  await says('the side column', await failed(reader, '#chside'), DESK_HREF);
  await shot(reader, 'b-reader-side');
  // a narrow window of the computer (the browser form, the column stacked under the fields)
  await reader.setViewportSize({width: 700, height: 900});
  await sleep(300);
  await says('the side column, 700 px wide', await failed(reader, '#chside'), DESK_HREF);
  await reader.locator('#chside [data-mt-failed]').first().scrollIntoViewIfNeeded();
  await shot(reader, 'b-reader-side-narrow');
  await reader.close();

  console.log('c) the video player\'s cloud');
  let player = await playerCloud(desk, 'player');
  await says('the player\'s cloud', await failed(player, '#cloud, body'), DESK_HREF);
  await shot(player, 'c-player-cloud');
  await player.close();

  console.log('d) the phone form: the reader and the player at 390 px');
  const phone = await ctxOf(true, false);
  reader = await readerCloud(phone, 'reader, phone', true);
  await says('the reader at 390 px', await failed(reader, 'body'), DESK_HREF);
  await shot(reader, 'd-reader-phone');
  await reader.close();
  player = await playerCloud(phone, 'player, phone', true);
  await says('the player at 390 px', await failed(player, 'body'), DESK_HREF);
  await shot(player, 'd-player-phone');
  await player.close();
  await phone.close();

  console.log('e) the link lands on the pair\'s translators');
  // pressed in the reader, as a person does
  reader = await readerCloud(desk, 'reader, the link');
  await failed(reader, '#cloud');
  await reader.locator('#cloud a[data-mt-settings]').click();
  await reader.waitForURL(u => u.pathname === '/settings/reading-help/' && u.hash === '#translators-fa-en');
  await reader.close();
  const rh = await open(desk, DESK_HREF, 'reading help');
  const pairRows = rh.locator('#translators-fa-en');
  await pairRows.waitFor({timeout: 15000});
  eq(await rh.locator('select[data-gloss="fa"]').inputValue(), 'en', 'Persian is open, glossed in English');
  /* in view: its top on the screen.  Less than one CSS px above 0 is allowed: the browser's jump to the #anchor
     scrolls by device pixels and a fractional layout, so the row's top was seen at -0.3125 px (a fifth to a third of
     a px is sub-pixel rounding, never a row scrolled past).  A whole pixel or more above the screen stays a fail */
  await until(() => pairRows.evaluate(el => { const r = el.getBoundingClientRect(); return r.top > -1 && r.top < innerHeight; }),
              5000, 'the pair\'s translators in view');
  passed++; console.log('  ok', 'the pair\'s translators in view');
  const rows = await rh.evaluate(() => Object.fromEntries([...document.querySelectorAll('#lang-fa [data-row^="model:fa-en~"]')]
    .map(r => [r.dataset.row.split('~')[1], r.textContent.replace(/\s+/g, ' ').trim()])));
  assert(/needs about 650 MB of memory while it works/.test(rows.quickmt || ''), 'quickmt\'s row: its memory: ' + rows.quickmt);
  assert(/needs about 2\.6 GB of memory while it works/.test(rows.nllb || ''), 'NLLB\'s row: its memory: ' + rows.nllb);
  assert(/needs about 2\.6 GB of memory while it works, and asks for 2\.9 GB free before it starts \(this computer has 1\.0 GB of memory free now\)/.test(rows.nllb || ''),
         'beside it, the figure its refusal names and what is free now: ' + rows.nllb);
  assert(/asks for 2\.9 GB free before it starts/.test(rows.shortline || ''),
         'the refused one\'s row names the refusal\'s own 2.9 GB: ' + rows.shortline);
  await shot(rh, 'e-reading-help');
  await rh.close();

  console.log('f) 8 GB free: the rule lets it run');
  await setFree(8_000_000_000);
  reader = await readerCloud(desk, 'reader, room');
  const out = reader.locator('#cloud .dmt .mtout');
  await out.waitFor({timeout: 15000});
  eq((await out.innerText()).trim(), LINE, 'the line made, with room for it');
  eq(await reader.locator('#cloud [data-mt-failed]').count(), 0, 'and nothing refused');
  await reader.close();
  await desk.close();
  await setFree(1_000_000_000);

  console.log('w) Words: the machine\'s reading and the help after the answer, computer and phone form');
  const IT_HREF = '/settings/reading-help/#translators-it-en';
  const wdesk = await ctxOf(false, false);
  await wordsRefusal(wdesk, 'Words, computer', false, IT_HREF);
  await wdesk.close();
  const wphone = await ctxOf(true, false);
  await wordsRefusal(wphone, 'Words, 390 px', true, IT_HREF);
  await wphone.close();

  console.log('g) in the app mode at a phone\'s width');
  await start({PARSEH_APP: 'android', PARSEH_APP_KEY: KEY});
  const app = await ctxOf(true, true);
  reader = await readerCloud(app, 'reader, app', true);
  // the computer's own translators do not exist in the app: Mozilla's alone is named
  await says('the reader in the app', await failed(reader, 'body'), '/m/settings/reading/#translators-fa-en',
             'Another translator for this pair: Mozilla’s translation models, which runs inside the reader itself. ' +
             'Settings → Reading help offers it, with its download size.', 'mozilla');
  await shot(reader, 'g-reader-app');
  await reader.locator('.m-dsheet a[data-mt-settings], #cloud a[data-mt-settings]').first().tap();
  await reader.waitForURL(u => u.pathname === '/m/settings/reading/', {timeout: 15000});
  const land = reader.locator('#translators-fa-en');
  await land.waitFor({timeout: 15000});
  await until(() => land.evaluate(el => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }),
              5000, 'the device\'s Reading help at the pair\'s translators');
  passed++; console.log('  ok', 'the link lands on the device\'s Reading help, at the pair\'s translators');
  const mine = await reader.locator('[data-item="model:fa-en~shortline"]').innerText();
  assert(/Needs about 2\.6 GB of memory while it works, and asks for 2\.9 GB free before it starts \(1\.0 GB of memory free now\)\./.test(mine),
         'the refused one\'s row: the memory it needs, and what is free now: ' + mine);
  await shot(reader, 'g-reading-help-app');
  await reader.close();
  player = await playerCloud(app, 'player, app', true);
  await says('the player in the app', await failed(player, 'body'), '/m/settings/reading/#translators-fa-en',
             'Another translator for this pair: Mozilla’s translation models, which runs inside the reader itself. ' +
             'Settings → Reading help offers it, with its download size.', 'mozilla');
  await shot(player, 'g-player-app');
  await player.close();
  await wordsRefusal(app, 'Words, app', true, '/m/settings/reading/#translators-it-en',
                     'Another translator for this pair: Mozilla’s translation models, which runs inside the reader itself. ' +
                     'Settings → Reading help offers it, with its download size.', 'mozilla');
  await app.close();

  await stop();
  console.log('h) nothing went wrong');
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
