// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, click, done, eq, failed, onPage, sleep, still, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/mt_choice.mjs
//      MT_SHOTS=<dir> saves the pictures of the computer's Reading help (a pair with one translator, with three, a
//      pair without English) and of what the parts drive
//
// THE TRANSLATORS' ROWS ON THE COMPUTER'S READING HELP, AND EVERY CALLER OF THE SEAM WITH TWO TRANSLATORS
// (a0.8.3, more translators 5.5), driven on the real hub (tests/words_harness.py's tree: the Italian pack with
// `forno`, whose only sentences nobody translated; the Italian fixture book with a chunk unglossed; an Italian
// video, a film of this machine, with a phrase unglossed), every store in the tree, mt/ too.  The translators are
// the tests' made-up ones, registered by PARSEH_TRANSLATORS alone (tests/fixtures/translators/): fixedline (runs
// on the server, Italian into English, always here), pageline (runs IN THE PAGE through its own adapter, Italian
// into English, here when its file is) and everypair (one download for every pair, English or not, run on the
// server, a non-commercial licence, the memory it needs said), beside the first translator of the registry.
//
//  a) THE ROWS: Settings -> Reading help, Italian glossed in English: one row per translator of this machine, in the
//     registry's order -- its name, where it runs, its size before anything is fetched, the memory it needs, its
//     licence (non-commercial said plainly), Get or Remove; the one in use says so, each other one installed offers
//     "Use this one"; Persian glossed in English: the made-up ones that cannot have it say why, with no button;
//     Persian glossed in Italian (no English): the first translator says why in its own words, the shared one
//     offers its one download
//  b) EVERY CALLER, the server-run one in use: the book reader's machine's reading (kept open in its own tab), the
//     video player's, Words' "Show a machine's reading", the Words pair's card, ParsehMT.reading in a page -- each
//     the fixed line, crediting it by name
//  c) "Use this one" on the page-run one, on the Reading help (POST /mt/api/prefer): the row says it is in use, as
//     chosen; the reader still open in the other tab makes its next line with it (lib/mt.js ParsehMT.forget, told
//     to every page), and so does every caller opened after; then the server-run one chosen again: every caller
//     back to its line
//  d) GET AND REMOVE through the page: the shared one got under Italian -> English (its size said, the job ends),
//     then shown here under Persian -> Italian as the same download, the band counting it once; removed from
//     there, the question saying first that it goes for every pair; gone from every pair
//  e) the Words pair's Remove takes the translator in use alone, says which reads after it, and the other stays
//  f) the licences page with four translators: each its own row, its folder, its licence
//  g) pictures (MT_SHOTS): a pair with one translator (nothing registered), with three, and a pair without English
//  h) nothing went wrong: no page error, no traceback, the checkout's config/ as it was, no request outside
//
// The hub refuses every address but this machine's, and a try at one fails the suite.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('MT_SHOTS') || '';
const HOME = Deno.env.get('HOME');
await Deno.mkdir(`${Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp'}`, {recursive: true});
const TMP = await Deno.makeTempDir({prefix: 'parseh-mt-choice-', dir: `${Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp'}`});
const td = new TextDecoder();
const FIX = `${root}/tests/fixtures/translators`;
const ALL = [`${FIX}/fixedline.py`, `${FIX}/pageline.py`, `${FIX}/everypair.py`].join(':');
const LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
const PLINE = 'THE PAGE LINE OF THE MADE-UP TRANSLATOR';
const NAME = 'The made-up translator of the tests';
const PNAME = 'The made-up translator that runs in the page';
const ENAME = 'The made-up translator of every pair';
const MOZ_NAME = 'Mozilla’s translation models';
async function run(cmd, args, env) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped', env}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';

// the tree: the Words harness's, the Italian pack with the sentences nobody translated, the Italian fixture book
// with one chunk unglossed, and an Italian video (a film of this machine) with one phrase unglossed
const SHAPE = String.raw`
import json, os, shutil, subprocess, sys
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
v = tmp / "root" / "youtube" / "videos" / "italian" / "it-choice-a1b2c3"
v.mkdir(parents=True)
(v / "video.json").write_text(json.dumps({"id": "it-choice-a1b2c3", "url": "", "title": "Il cane",
    "title_native": "Il cane", "channel": "", "language": "it", "gloss": "en", "duration": "0:10"}), encoding="utf-8")
(v / "annotations.json").write_text(json.dumps({"video": "it-choice-a1b2c3", "language": "it", "segments": [
    {"start": 0, "text": "Il cane dorme.", "chunks": [{"fa": "Il cane dorme."}]}]}), encoding="utf-8")
(v / "media.mp4").write_bytes(b"not a film")
print(rel)
`;
// mt/ with the first translator's files as an install leaves them (its bytes made up: its adapter never makes a
// line here) -- for the pictures, where it is one of three
const OLD_MT = String.raw`
import json, sys
from pathlib import Path
sys.path.insert(0, "lib")
import getmt
mt = Path(sys.argv[1])
(mt / "engine").mkdir(parents=True)
for f in getmt.ENGINE_FILES:
    (mt / "engine" / f).write_text("// not an engine", encoding="utf-8")
(mt / "engine" / "meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION}))
for a, b in (("it", "en"), ("fa", "en")):
    d = mt / ("%s-%s" % (a, b))
    d.mkdir()
    names = {"model": "model.bin", "lex": "lex.bin", "vocab": "vocab.spm"}
    for n in names.values():
        (d / n).write_bytes(b"x" * 9000000)
    (d / "meta.json").write_text(json.dumps({"from": a, "to": b, "files": names, "version": "1.0",
                                             "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE,
                                             "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}))
`;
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

let hub = null, B = '', said = '';
const log = {join: () => hub ? hub.log() : said};   // the hub's words, the one running or the last one
// the boot code is run from a file of it (python -c before), with the same arguments after it
const BOOT = TMP + '/serve_boot.py';
async function start(env, mtDir) {
  await stop();
  await Deno.writeTextFile(BOOT, SERVE);
  hub = await startServer({harness: BOOT, args: [TMP, '{port}', mtDir], ready: '/__ready', ms: 90000,
                           env: Object.assign({}, {PARSEH_TRANSLATORS: ''}, env)});
  B = hub.base;
}
async function stop() {
  if (!hub) return;
  await hub.stop();
  said = hub.log();
  hub = null;
  if (said.includes(NETWORK_ASKED)) throw Error('FAIL: the hub tried to reach the network:\n' + said);
  if (/Traceback/.test(said)) throw Error('FAIL: the hub printed a traceback:\n' + said);
}

const errors = [], outside = [];
const KNOWN = [/Failed to load resource: the server responded with a status of 404/,
               // the film of the video is a few bytes no browser plays
               /media\.mp4|MEDIA_ERR|NotSupportedError|no supported source/i];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404 && !/media\.mp4/.test(r.url())) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
let browser, failure;
async function ctxOf(phone) {
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
                        userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36'}
    : {viewport: {width: 1280, height: 900}};
  const ctx = await browser.newContext(Object.assign(opts, {serviceWorkers: 'block'}));
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => { outside.push(route.request().url()); return route.abort(); });
  const mode = phone ? 'mobile' : 'browser';
  await ctx.addCookies([{name: 'parseh_mode', value: mode, url: B}]);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, mode);
  return ctx;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
// THE PAIR'S MACHINE CARD, folded under its name since a0.8.5 (the UI review, D3), opened as a person opens it: once the
// page has drawn its cards and the card stands still (its followers draw the page again as their answers come), a tap
// on its heading; then open, and STILL open half a second on (a draw that closed a card just opened would be the
// page's), its Remove in sight
async function openMachineCard(page) {
  const card = () => page.evaluate(() => { const d = document.querySelector('[data-wd-machine-card]');
    return d ? (d.open ? 'open ' : 'closed ') + d.innerHTML.length : ''; });
  const was = await still(card, 'the machine card drawn and standing still', {quiet: 400, ms: 20000});
  if (!was.startsWith('open')) await click(page, '[data-wd-machine-card] > summary', "the machine card's heading");
  await onPage(page, () => { const d = document.querySelector('[data-wd-machine-card]'); return !!(d && d.open); }, null,
               'the machine card open');
  const now = await still(card, 'the machine card standing still once opened', {quiet: 500, ms: 15000});
  assert(now.startsWith('open'), 'the machine card a person opened stays open: ' + now);
  await onPage(page, () => { const b = document.querySelector('[data-wd-mach-drop]'); return !!(b && b.offsetParent); }, null,
               'its Remove in sight');
}
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const studied = async page => {
  await until(async () => (await cur(page)) || await page.locator('#study-done').isVisible(), 'an exercise or the end', {ms: 10000});
  return await cur(page);
};

// ---- the Reading help, as the page draws it: the Italian card glossed in `gloss`, its translators' rows
async function readingHelp(ctx, label = 'reading help') {
  const page = await open(ctx, '/settings/reading-help/', label);
  await page.waitForSelector('select[data-gloss]');
  return page;
}
async function pick(page, code, gloss) {
  // a language not on the shelf is one line until opened
  if (!(await page.locator(`#lang-${code}`).count())) {
    await page.locator(`[data-open="${code}"]`).click();
    await page.locator(`#lang-${code}`).waitFor();
  }
  await page.locator(`select[data-gloss="${code}"]`).selectOption(gloss);
  await sleep(150);
}
async function trRows(page, code, gloss) {
  return page.evaluate(([code, gloss]) => [...document.querySelectorAll(`#lang-${code} [data-row^="model:${code}-${gloss}"]`)].map(r => ({
    row: r.dataset.row,
    name: (r.querySelector('.it-name') || {}).textContent || '',
    state: [...r.querySelectorAll('.st')].map(s => s.textContent.trim()),
    text: r.textContent.replace(/\s+/g, ' ').trim(),
    buttons: [...r.querySelectorAll('.it-act button')].map(b => b.textContent.trim()),
    inUse: !!r.querySelector('[data-in-use]'), nc: !!r.querySelector('[data-nc]'),
  })), [code, gloss]);
}
const byRow = rows => Object.fromEntries(rows.map(r => [r.row, r]));

// ---- the callers
// the reader: the reading help switched on, the unglossed chunk hovered, the cloud open; its line and its credit
async function readerLine(reader) {
  await reader.mouse.move(5, 5);
  await reader.evaluate(() => { if (typeof closeCloud === 'function') closeCloud(); });
  await sleep(200);
  await reader.locator('.p1 [data-c="0"]').first().hover();
  await reader.waitForFunction(() => cloudC === 0 && !document.querySelector('#cloud').hidden);
  const mt = reader.locator('#cloud .dmt .mtout');
  await mt.waitFor({timeout: 15000});
  return {line: (await mt.innerText()).trim(), by: (await reader.locator('#cloud .dmt .dsrc').innerText()).trim()};
}
async function openReader(ctx) {
  const reader = await open(ctx, `/books/${BOOK}/reader/`, 'reader');
  await reader.waitForFunction(() => typeof DICT !== 'undefined' && typeof ParsehMT !== 'undefined', null, {timeout: 15000});
  await reader.evaluate(() => ParsehMT.has(LANG.code, GLOSS.code).catch(() => null));
  await reader.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  return reader;
}
// the video player: its reading help on, the unglossed phrase hovered, the cloud's machine's reading
async function playerLine(ctx) {
  const p = await open(ctx, '/youtube/v/it-choice-a1b2c3/', 'player');
  await p.waitForFunction(() => window.ParsehPlayer && document.querySelectorAll('#segs .seg').length === 1, null, {timeout: 20000});
  await p.evaluate(() => ParsehMT.has('it', 'en').catch(() => null));
  await until(async () => !(await p.locator('#dictmode').isHidden()), 'the reading help\'s switch offered', {ms: 10000});
  if (!(await p.locator('#dictmode').evaluate(b => b.classList.contains('on')))) await p.locator('#dictmode').click();
  const phrase = p.locator('#segs .seg .fa [data-c], #segs .seg .fa .w, #segs .seg .fa span').first();
  await phrase.hover();
  const mt = p.locator('.dmt .mtout');
  await mt.first().waitFor({timeout: 15000});
  const out = {line: (await mt.first().innerText()).trim(), by: (await p.locator('.dmt .dsrc').first().innerText()).trim()};
  await p.close();
  return out;
}
// Words: "Show a machine's reading" under forno's sentence, and the ⓘ sheet's credit
async function wordsLine(ctx) {
  // forno not studied yet: its first exercise is the bank cloze, read with the sentence
  for await (const e of Deno.readDir(`${TMP}/words`)) if (e.isDirectory)
    await Deno.remove(`${TMP}/words/${e.name}/schedule`, {recursive: true}).catch(() => {});
  // THE NEW WORD IS DRAWN (a0.8.5: seeded by the day and the pair's answers): another word of the topic, written as a
  // review due far ahead with k answers behind it, moves the pair's seed until the server's own `next` names forno
  const old = '2026-01-10T09:00:00+00:00';
  const later = k => ({head: 'riva', trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
  await Deno.mkdir(`${TMP}/words/it-en/schedule`, {recursive: true});
  for (let k = 0; k < 60; k++) {
    await Deno.writeTextFile(`${TMP}/words/it-en/schedule/riva.json`, JSON.stringify(later(k)));
    const r = await (await fetch(B + '/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code: 'it', gloss: 'en', filter: {topic: 'noun.artifact'}})})).json();
    if (r && r.unit === 'forno') break;
  }
  const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'study forno');
  eq((await studied(st)).unit, 'forno', 'Words: forno, from a sentence nobody translated');
  const go = st.locator('[data-wd-machine-go]');
  await go.waitFor({timeout: 10000});
  await go.click();
  const line = st.locator('[data-wd-machine-line]');
  await line.waitFor({timeout: 30000});
  const text = (await line.locator('bdi').innerText()).trim();
  await st.locator('#btn-origin').click();
  const credit = await st.locator('.wd-sheet [data-wd-machine-credit]').innerText();
  const direct = await st.evaluate(() => ParsehMT.reading('it', 'en', 'Il forno è caldo.').then(r => [r.text, r.by.provider]));
  await st.close();
  return {line: text, by: credit, direct};
}
async function pairCard(ctx) {
  const pair = await open(ctx, '/words/it-en/', 'pair it-en');
  await pair.waitForSelector('[data-wd-machine-card]');
  const t = await pair.locator('[data-wd-machine-card]').innerText();
  await pair.close();
  return t;
}
// every caller at once, the reader the one kept open in its own tab
async function callers(ctx, reader, line, name, provider, who) {
  const r = await readerLine(reader);
  eq(r.line, line, `${who}: the book reader's machine's reading (its tab open since before)`);
  const p = await playerLine(ctx);
  eq(p.line, line, `${who}: the video player's machine's reading`);
  const w = await wordsLine(ctx);
  eq(w.line, line, `${who}: Words' machine's reading under the sentence`);
  assert(w.by.includes(name), `${who}: the ⓘ sheet credits it by name: ${w.by}`);
  eq(w.direct, [line, provider], `${who}: ParsehMT.reading answers its line, naming it`);
  const card = await pairCard(ctx);
  assert(card.includes(name), `${who}: the Words pair's card names it`);
  return {r, p};
}

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});

console.log('a) the rows: one per translator of this machine');
const MT = `${TMP}/mt`;
await Deno.mkdir(`${MT}/pageline`, {recursive: true});
await Deno.writeTextFile(`${MT}/pageline/it-en`, 'made up\n');
await start({PARSEH_TRANSLATORS: ALL}, MT);
const desk = await ctxOf(false);
const rh = await readingHelp(desk);
await pick(rh, 'it', 'en');
{
  const rows = byRow(await trRows(rh, 'it', 'en'));
  // the real translators of a computer (lib/translators.py ORDER: Mozilla's, quickmt, NLLB), then the made-up ones
  eq(Object.keys(rows), ['model:it-en~mozilla', 'model:it-en~quickmt', 'model:it-en~nllb', 'model:it-en~fixedline',
                         'model:it-en~pageline', 'model:it-en~everypair'],
     'Italian → English: one row per translator, in the registry\'s order');
  const [m, f, p, e] = ['mozilla', 'fixedline', 'pageline', 'everypair'].map(id => rows['model:it-en~' + id]);
  // the real computer's translators: offered with their size, where they run, and NLLB's licence said plainly
  const q = rows['model:it-en~quickmt'], nl = rows['model:it-en~nllb'];
  assert(q.buttons.includes('Get it') && /MB to download/.test(q.text) && /Runs on the computer Parseh runs on/.test(q.text),
         'quickmt, not here: its size before anything is fetched, where it runs, Get it: ' + q.text);
  assert(nl.buttons.includes('Get it') && /GB to download/.test(nl.text) && nl.nc && /non-commercial use only/.test(nl.text),
         'NLLB, not here: its size, and non-commercial use said plainly: ' + nl.text);
  eq([m.name, f.name, p.name, e.name], [MOZ_NAME, NAME, PNAME, ENAME], 'each named');
  assert(/MB to download/.test(m.text) && m.buttons.includes('Get it'), 'the first, not here: its size before anything is fetched, and Get it: ' + m.text);
  assert(/Runs inside the reader itself/.test(m.text) && /Runs inside the reader itself/.test(p.text), 'the page-run ones say where they run');
  assert(/Runs on the computer Parseh runs on/.test(f.text) && /Runs on the computer Parseh runs on/.test(e.text), 'and the server-run ones');
  assert(f.state.includes('✓ Installed') && p.state.includes('✓ Installed'), 'the two installed say so');
  eq([f.inUse, p.inUse, f.state.includes('● In use')], [true, false, true], 'the one in use says so (the registry\'s order: nobody chose, none got)');
  assert(p.buttons.includes('Use this one') && !f.buttons.includes('Use this one'), 'the other installed one offers "Use this one"');
  assert(f.text.includes('CC0 (a test fixture)') && f.text.includes('The made-up translator of the tests'), 'its licence and whose models');
  assert(/1\.4 GB to download/.test(e.text) && /one download for every pair it translates/.test(e.text) &&
         /needs about 2\.4 GB of memory while it works/.test(e.text), 'the shared one: its size, one download for every pair, its memory: ' + e.text);
  assert(e.nc && /non-commercial use only/.test(e.text) && !f.nc, 'a non-commercial licence said plainly, on its row only');
  assert(!/better|more accurate|more reliable|best/i.test(Object.values(rows).map(r => r.text).join(' ')), 'nothing compares them');
}
await pick(rh, 'fa', 'en');
{
  const rows = byRow(await trRows(rh, 'fa', 'en'));
  const f = rows['model:fa-en~fixedline'], p = rows['model:fa-en~pageline'];
  assert(f && f.state.includes('– No model') && !f.buttons.length && /has no model for Persian → English/.test(f.text),
         'Persian → English: a translator that cannot have it says why, with no button: ' + (f && f.text));
  assert(p && !p.buttons.length, 'nor the page-run one');
}
await pick(rh, 'fa', 'it');
{
  const rows = byRow(await trRows(rh, 'fa', 'it'));
  const m = rows['model:fa-it~mozilla'], e = rows['model:fa-it~everypair'];
  assert(m && m.state.includes('– No model') && /to and from English, and Persian → Italian is not among them/.test(m.text) && !m.buttons.length,
         'Persian → Italian: the first translator says why in its own words (its models go to and from English): ' + (m && m.text));
  assert(e && e.buttons.includes('Get it') && /1\.4 GB/.test(e.text), 'the shared one offers its one download for a pair without English');
}
await shot(rh, 'a-computer-rows');

console.log('b) every caller, the server-run one in use');
{
  // the cloze first (the production direction): its machine's reading is offered with the sentence
  const pair = await open(desk, '/words/it-en/', 'pair it-en, direction');
  await pair.waitForSelector('.wd-settings');
  await pair.locator('.wd-settings summary').click();
  const resp = pair.waitForResponse(r => r.url().endsWith('/words/api/settings') && r.request().method() === 'POST');
  await pair.locator('.wd-settings [data-setting="direction"] select').selectOption('production');
  eq((await resp).status(), 200, 'Words: the production direction set, on the pair\'s page');
  await pair.close();
}
const reader = await openReader(desk);
await callers(desk, reader, LINE, NAME, 'fixedline', 'the server-run one in use');

console.log('c) "Use this one": the page-run one, then the server-run one again');
await rh.bringToFront();
await pick(rh, 'it', 'en');
{
  const asked = rh.waitForRequest(q => q.url().endsWith('/mt/api/prefer'));
  await rh.locator('[data-row="model:it-en~pageline"] [data-prefer]').click();
  eq(JSON.parse((await asked).postData()), {from: 'it', to: 'en', provider: 'pageline'}, 'the page asks the computer to use it');
  await until(async () => (byRow(await trRows(rh, 'it', 'en'))['model:it-en~pageline'] || {}).inUse, 'the row redrawn', {ms: 10000});
  const rows = byRow(await trRows(rh, 'it', 'en'));
  assert(/In use for Italian → English, as you chose\./.test(rows['model:it-en~pageline'].text), 'it says it is in use, as chosen');
  assert(rows['model:it-en~fixedline'].buttons.includes('Use this one'), 'the other one now offers "Use this one"');
  await shot(rh, 'c-chosen');
}
await reader.bringToFront();
const viaPage = await callers(desk, reader, PLINE, PNAME, 'pageline', 'the page-run one chosen');
assert(await reader.evaluate(() => (window.__pagelineCalls || []).length > 0), 'the reader\'s line was made in the page, by its adapter');
await rh.bringToFront();
await rh.locator('[data-row="model:it-en~fixedline"] [data-prefer]').click();
await until(async () => (byRow(await trRows(rh, 'it', 'en'))['model:it-en~fixedline'] || {}).inUse, 'the row redrawn', {ms: 10000});
await reader.bringToFront();
await callers(desk, reader, LINE, NAME, 'fixedline', 'the server-run one chosen again');
assert(viaPage.r.by.includes('The tests\' second made-up translator'), 'the reader credited the page-run one\'s source: ' + viaPage.r.by);
await reader.close();

console.log('d) Get and Remove of the shared one, through the page');
await rh.bringToFront();
await pick(rh, 'it', 'en');
const keptBefore = await rh.locator('#rh-band .n').first().innerText();
await rh.locator('[data-row="model:it-en~everypair"] [data-get]').click();
await until(async () => (byRow(await trRows(rh, 'it', 'en'))['model:it-en~everypair'] || {}).state?.includes('✓ Installed'), 'the shared one got', {ms: 20000});
eq(await Deno.stat(`${MT}/everypair/model`).then(() => true, () => false), true, 'its one file is here');
await rh.reload();
await rh.waitForSelector('select[data-gloss]');
await pick(rh, 'fa', 'it');
{
  const e = byRow(await trRows(rh, 'fa', 'it'))['model:fa-it~everypair'];
  assert(e.state.includes('✓ Installed') && /1\.4 GB/.test(e.text) && /one download for every pair it translates/.test(e.text),
         'Persian → Italian: the same download, installed: ' + e.text);
  const band = await rh.locator('#rh-band .n').first().innerText();
  assert(/^1\.4 GB$/.test(band), `the band counts it once (1.4 GB, not once per pair): ${band} (before: ${keptBefore})`);
  const w = (await (await fetch(B + '/mt/api/which?from=fa&to=it')).json()).translator;
  eq([w.provider, w.runs], ['everypair', 'server'], 'a pair without English now has a translator');
  await shot(rh, 'd-shared-here');
  await rh.locator('[data-row="model:fa-it~everypair"] [data-remove]').click();
  const said = await rh.locator('[data-row="model:fa-it~everypair"] .ask .said').innerText();
  assert(/removing it here removes it for every pair/.test(said) && /1\.4 GB/.test(said), 'the question says first that it goes for every pair: ' + said);
  await shot(rh, 'd-shared-remove-asked');
  await rh.locator('[data-row="model:fa-it~everypair"] [data-yes]').click();
  await until(async () => (byRow(await trRows(rh, 'fa', 'it'))['model:fa-it~everypair'] || {}).buttons?.includes('Get it'), 'removed', {ms: 10000});
  eq(await Deno.stat(`${MT}/everypair/model`).then(() => true, () => false), false, 'its file is gone');
  eq((await (await fetch(B + '/mt/api/which?from=it&to=de')).json()).translator, null, 'and from every pair');
}

console.log('e) the Words pair\'s Remove takes the one in use alone');
{
  await fetch(B + '/mt/api/prefer', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({from: 'it', to: 'en', provider: 'pageline'})});
  const pair = await open(desk, '/words/it-en/', 'pair it-en, remove');
  // folded under its name since a0.8.5 (the UI review, D3), as in tests/mt_seam.mjs: opened before it is used
  await openMachineCard(pair);
  await pair.locator('[data-wd-mach-drop]').click();
  const sheet = await pair.locator('.wd-sheet').innerText();
  assert(sheet.includes(PNAME) && sheet.includes(NAME + ' reads its sentences from then on'), 'the sheet names the one that goes and the one that reads after it: ' + sheet);
  const sent = pair.waitForRequest(q => q.url().endsWith('/lookup/api/dropmodel'));
  await pair.locator('[data-wd-mach-drop-go]').click();
  eq(JSON.parse((await sent).postData()).provider, 'pageline', 'the removal names it');
  await until(async () => !(await Deno.stat(`${MT}/pageline/it-en`).then(() => true, () => false)), 'its file gone', {ms: 10000});
  const w = (await (await fetch(B + '/mt/api/which?from=it&to=en')).json()).translator;
  eq(w.provider, 'fixedline', 'the other one stays, and reads');
  await pair.close();
}

console.log('f) the licences page with four translators');
{
  const lic = await open(desk, '/licences/', 'licences');
  const t = await lic.locator('body').innerText();
  for (const n of [MOZ_NAME, NAME, PNAME, ENAME]) assert(t.includes('Translation models · ' + n), 'a row of its own: ' + n);
  assert(/One for every pair of languages it translates, in mt\/everypair\//.test(t), 'the shared one: one download, its own folder');
  assert(/One per pair of languages, in mt\/pageline\//.test(t), 'another one: its own folder');
  assert(t.includes('CC-BY-NC-4.0 (a test fixture)'), 'each its licence');
  await lic.close();
}
await rh.close();
await desk.close();

console.log('g) pictures: one translator, three, a pair without English');
if (SHOTS) {
  // one: nothing registered, the first translator's Italian model here
  const one = `${TMP}/mt-one`;
  await Deno.mkdir(one);
  { const o = await run(PY, ['-c', OLD_MT, one]); if (o.code) throw Error(o.err); }
  await start({}, one);
  let c = await ctxOf(false);
  let p = await readingHelp(c, 'pictures, one');
  await pick(p, 'it', 'en');
  await p.locator('#lang-it').screenshot({path: `${SHOTS}/computer-one-translator-it-en.png`});
  await c.close();
  c = await ctxOf(true);
  p = await readingHelp(c, 'pictures, one, phone');
  await pick(p, 'it', 'en');
  await p.locator('#lang-it').screenshot({path: `${SHOTS}/computer-phone-one-translator-it-en.png`});
  await c.close();
  // three: the first, the server-run stand-in and the shared stand-in, two of them here (the choice shows)
  const three = `${TMP}/mt-three`;
  await Deno.mkdir(three);
  { const o = await run(PY, ['-c', OLD_MT, three]); if (o.code) throw Error(o.err); }
  await start({PARSEH_TRANSLATORS: [`${FIX}/fixedline.py`, `${FIX}/everypair.py`].join(':')}, three);
  c = await ctxOf(false);
  p = await readingHelp(c, 'pictures, three');
  await pick(p, 'it', 'en');
  await p.locator('#lang-it').screenshot({path: `${SHOTS}/computer-three-translators-it-en.png`});
  await pick(p, 'fa', 'it');
  await p.locator('#lang-fa').screenshot({path: `${SHOTS}/computer-no-english-fa-it.png`});
  await c.close();
  c = await ctxOf(true);
  p = await readingHelp(c, 'pictures, three, phone');
  await pick(p, 'it', 'en');
  await p.locator('#lang-it').screenshot({path: `${SHOTS}/computer-phone-three-translators-it-en.png`});
  await pick(p, 'fa', 'it');
  await p.locator('#lang-fa').screenshot({path: `${SHOTS}/computer-phone-no-english-fa-it.png`});
  eq(await p.evaluate(() => document.scrollingElement.scrollWidth - innerWidth), 0, 'at a phone\'s width: nothing sideways');
  await c.close();
} else console.log('  (MT_SHOTS names no folder: no pictures)');

console.log('i) the phase-2 mends (a0.8.3): what the rows, the reader and the Words pair say');
{
  // the contrast of a text against what it stands on, as a person sees it (WCAG's relative luminance)
  const contrast = (page, sel) => page.evaluate(sel => {
    const el = document.querySelector(sel);
    if (!el) return 0;
    const rgb = c => (c.match(/[\d.]+/g) || []).map(Number);
    const lum = ([r, g, b]) => [r, g, b].map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; })
      .reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
    let bg = null;
    for (let e = el; e && !bg; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length === 3 || (c.length === 4 && c[3] > .5)) bg = c.slice(0, 3); }
    bg = bg || [255, 255, 255];
    const [a, b] = [lum(rgb(getComputedStyle(el).color).slice(0, 3)), lum(bg)].sort((x, y) => y - x);
    return (a + .05) / (b + .05);
  }, sel);
  const theme = (page, t) => page.evaluate(t => document.documentElement.setAttribute('data-theme', t), t).then(() =>
    page.emulateMedia({colorScheme: t}));
  // ONE TRANSLATOR (fault 2): Mozilla's Italian model alone, the made-up ones not registered: it says it is in use
  const one = `${TMP}/mt-p2-one`;
  await Deno.mkdir(one);
  { const o = await run(PY, ['-c', OLD_MT, one]); if (o.code) throw Error(o.err); }
  await start({}, one);
  let c = await ctxOf(false);
  let p = await readingHelp(c, 'p2, one');
  await pick(p, 'it', 'en');
  let rows = byRow(await trRows(p, 'it', 'en'));
  const m = rows['model:it-en~mozilla'];
  assert(m.state.includes('● In use') && m.inUse && /In use for Italian → English\./.test(m.text) && !m.buttons.includes('Use this one'),
         'one translator here: it says it is in use, with nothing to choose: ' + m.text);
  // THE PROGRAM'S SHARE SAID (fault 6): quickmt's size names the program that runs it, which comes with the first
  // model; the source line names no "<from>-<to>"
  const q = rows['model:it-en~quickmt'];
  if (q && q.buttons.includes('Get it')) {
    // the share is said while the program is still to come: the full set-up has it already (ct2translate: (0, 0)
    // where it is ready), so there the size names no program
    const prog = await p.evaluate(() => { try { return ((JSON.parse(document.getElementById('rh-state').textContent).sizes || {})
      ['model:it-en~quickmt'] || {}).program || 0; } catch (_e) { return -1; } });
    assert(prog >= 0, 'the page\'s own state says the program\'s share (#rh-state)');
    if (prog > 0) assert(/the program that runs it, got with the first model that needs it/.test(q.text), 'quickmt\'s size says the program\'s share: ' + q.text);
    else assert(!/the program that runs it/.test(q.text), 'the program already here: quickmt\'s size names no share of it: ' + q.text);
    assert(!/<from>|<to>/.test(q.text), 'quickmt\'s source line names no placeholder: ' + q.text);
  }
  // THE SOURCE AND LICENCE LINE READABLE (fault 10), light and dark
  for (const t of ['light', 'dark']) {
    await theme(p, t);
    const k = await contrast(p, '#lang-it [data-row="model:it-en~mozilla"] .it-lic');
    assert(k >= 4.5, `${t}: the row's source and licence line reads at ${k.toFixed(2)}:1 (>= 4.5)`);
  }
  await theme(p, 'light');
  // A PAIR BESIDE THE ONE PICKED UNDER ITS OWN HEADING (fault 5): Persian glossed in Italian, Mozilla's Persian →
  // English here: its row under "Kept for Persian → English", not counted in the card's "N of M"
  await pick(p, 'fa', 'it');
  const head = p.locator('#lang-fa [data-beside="fa-en"]');
  eq(await head.count(), 1, 'Persian–Italian: the pair beside it has a heading');
  assert((await head.innerText()).includes('Kept for Persian → English'), 'naming the pair: ' + await head.innerText());
  const order = await p.evaluate(() => [...document.querySelectorAll('#lang-fa [data-beside], #lang-fa [data-row^="model:fa-en"]')].map(e => e.dataset.beside ? 'head' : e.dataset.row));
  eq(order[0], 'head', 'the heading comes before the rows it names: ' + order.join(', '));
  // THE EXAMPLE IN THE PAIR'S LANGUAGE OR NONE (fault 4): no English line under a pair glossed in Italian
  eq(await p.locator('#lang-fa [data-row="corpus:fa-it"] .vig, #lang-fa [data-row^="model:fa-it"] .vig').count(), 0,
     'Persian glossed in Italian: no English example beside its rows');
  await pick(p, 'fa', 'en');
  assert(await p.locator('#lang-fa [data-row^="model:fa-en~quickmt"] .vig').count() <= 1, 'glossed in English the example stays');
  // OTHER LANGUAGES (fault 22): a translator's size names it, and a shared one says it is one download
  const de = await p.locator('[data-other="de"] .sum').innerText().catch(() => '');
  if (de) {
    assert(!/translation model \d/.test(de), 'Other languages: no bare "translation model" size: ' + de);
    assert(de.includes(MOZ_NAME) || de.includes('quickmt'), 'each translator named by its size: ' + de);
  }
  await c.close();
  // THE ONE IN USE REMOVED (fault 27): the question says who reads the pair after it, or that nothing does
  const two = `${TMP}/mt-p2-two`;
  await Deno.mkdir(two);
  { const o = await run(PY, ['-c', OLD_MT, two]); if (o.code) throw Error(o.err); }
  await start({PARSEH_TRANSLATORS: `${FIX}/fixedline.py`}, two);
  c = await ctxOf(false);
  p = await readingHelp(c, 'p2, two');
  await pick(p, 'it', 'en');
  rows = byRow(await trRows(p, 'it', 'en'));
  const used = Object.values(rows).find(r => r.inUse && r.buttons.some(b => /Remove/.test(b)));
  const other = Object.values(rows).find(r => r !== used && r.state.includes('✓ Installed'));
  await p.locator(`[data-row="${used.row}"] [data-remove]`).click();
  let said = await p.locator(`[data-row="${used.row}"] .ask .said`).innerText();
  assert(said.includes(other.name + ' reads Italian → English after it.'), 'removing the one in use says which reads after it: ' + said);
  await p.locator(`[data-row="${used.row}"] [data-cancel]`).click();
  // the made-up one alone (the first's model removed): nothing reads after it
  await p.locator('[data-row="model:it-en~mozilla"] [data-remove]').click();
  await p.locator('[data-row="model:it-en~mozilla"] [data-yes]').click();
  await until(async () => (byRow(await trRows(p, 'it', 'en'))['model:it-en~mozilla'] || {}).buttons?.includes('Get it'), 'Mozilla\'s removed', {ms: 10000});
  await p.locator('[data-row="model:it-en~fixedline"] [data-remove]').click();
  said = await p.locator('[data-row="model:it-en~fixedline"] .ask .said').innerText();
  assert(/After it Italian → English has no machine’s reading/.test(said), 'the last one: the pair will have no machine\'s reading: ' + said);
  await p.locator('[data-row="model:it-en~fixedline"] [data-cancel]').click();
  // THE READER AT 1280 (fault 1): the cloud over the first chunk shows its machine's reading and the translator's
  // name, not cut off above the chunk; the credit readable in both palettes (fault 9)
  const rd = await openReader(c);
  await rd.setViewportSize({width: 1280, height: 900});
  for (const t of ['light', 'dark']) {
    await rd.reload();
    await rd.waitForFunction(() => typeof DICT !== 'undefined' && typeof ParsehMT !== 'undefined', null, {timeout: 15000});
    await rd.evaluate(() => ParsehMT.has(LANG.code, GLOSS.code).catch(() => null));
    await rd.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
    await theme(rd, t);
    const got = await readerLine(rd);
    eq(got.line, LINE, `${t}: the reader's line is the made-up translator's`);
    await sleep(300);
    const seen = await rd.evaluate(() => {
      const s = document.querySelector('#cloud .dmt .dsrc'), r = s.getBoundingClientRect();
      const at = document.elementFromPoint(r.left + Math.min(20, r.width / 2), r.top + r.height / 2);
      return {top: r.top, bottom: r.bottom, vh: innerHeight, hit: !!(at && s.contains(at) || at === s)};
    });
    assert(seen.hit && seen.top >= 0 && seen.bottom <= seen.vh, `${t}: at 1280 the credit under the machine's reading is in sight: ` + JSON.stringify(seen));
    const k = await contrast(rd, '#cloud .dmt .dsrc');
    assert(k >= 4.5, `${t}: the credit under the reader's machine's reading reads at ${k.toFixed(2)}:1 (>= 4.5)`);
  }
  await rd.close();
  // THE WORDS PAIR'S CARD NAMES ITS TRANSLATOR (fault 14), and its Remove says which
  const pair = await open(c, '/words/it-en/', 'p2 pair');
  // folded under its name since a0.8.5 (the UI review, D3), as in tests/mt_seam.mjs: opened before it is used
  await openMachineCard(pair);
  const said2 = await pair.locator('[data-wd-mach-said]').innerText(), btn = await pair.locator('[data-wd-mach-drop]').innerText();
  assert(said2.startsWith(NAME + ' reads Italian into English here'), 'the card names the translator in use: ' + said2);
  eq(btn, 'Remove ' + NAME + ' for Italian → English…', 'its Remove names what goes');
  await pair.close();
  await c.close();
}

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
if (failure) { failed(String(failure.message || failure)); console.log(log.join('').slice(-3000)); }
done();
