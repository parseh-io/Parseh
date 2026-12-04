// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/ar_dialect_panel.mjs
//      PARSEH_KEEP=1 keeps the temporary tree
//
// AN ARABIC TEXT IN A DIALECT (a0.6.1), driven in the book reader and in the video player on the REAL hub: serve.main()
// over a temporary tree with two small Arabic dictionaries built here (the standard one, and Egyptian's: dict/ar.egy.db),
// a copy of the Arabic fixture book and video, two chunks and two captions of which are the sentence `هيكتب دلوقتي`.
// Every action is the page's own: the dictionary switched on, a chunk hovered, the variety chosen in the cloud.
//
//  a) in the reader: the dictionary block has a "written in" row, on the standard language at first; read as standard,
//     دلوقتي is not found and هيكتب finds no verb; Egyptian chosen in the row is written into book.json; the next chunk
//     finds دلوقتي in Egyptian's dictionary, its card saying so, and هيكتب as كتب through the future's ha-; the standard
//     entry قلب, romanised qalb as standard Arabic, is ʾalb once the text is Egyptian (12.29, lib/lang/ar.egy.ipa.json),
//     and كتابا, kitāban as standard Arabic, is kitāb without its case ending (a0.6.3 R2)
//  b) the same in the player, written into video.json
//  c) a language without varieties shows no row, and asks nothing about them
//  e) (a0.6.3) the translated sentences: two small corpora built here (corpus/ar-en.db and corpus/ar.egy-en.db). Read
//     as standard, only standard Arabic's, unlabelled; read as Egyptian, Egyptian's first, then standard Arabic's, each
//     saying which it is, in the cloud and in both sources columns; a variety change makes the reader ask again;
//     Levantine (offered, not here) and Gulf (too few at Tatoeba) say so in a plain line; Settings → Reading help has
//     a row per dialect: Egyptian installed, Levantine offered with its size, Gulf and Moroccan "Too few yet"
//  d) no page threw or had a request refused; the hub printed no traceback; the owner's files are untouched
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'parseh-ar-dialect-'});
const td = new TextDecoder();
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const eq = (got, want, m) => assert(same(got, want),
  m + (same(got, want) ? '' : ': got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want)));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const norm = s => String(s || '').replace(/[‌‍]/g, '').replace(/\s+/g, ' ').trim();
async function until(fn, what, ms = 15000) {
  const t = Date.now();
  for (;;) {
    const v = await fn();
    if (v) return v;
    if (Date.now() - t > ms) throw Error('FAIL: timed out: ' + what);
    await sleep(60);
  }
}
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
async function py(code, ...args) {
  const r = await run(PY, ['-c', code, ...args]);
  if (r.code) throw Error(r.err || r.out);
  return r.out;
}
function freePort() {
  const l = Deno.listen({hostname: '127.0.0.1', port: 0});
  const p = l.addr.port;
  l.close();
  return p;
}
function drain(stream, sink) {
  (async () => {
    const r = stream.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; sink.push(value); }
  })();
}

const SENTENCE = 'هيكتب دلوقتي قلب كتابا';
const BUILD = String.raw`
import json, os, shutil, subprocess, sys
from pathlib import Path
REPO = Path(os.getcwd())
sys.path[:0] = ['youtube/lib', 'lib', 'tests']
import annwrite, check_annotations as CA, lookup, texwrite
tmp, text = Path(sys.argv[1]), sys.argv[2]
root = tmp / 'root'
for d in (root / 'youtube' / 'videos', tmp / 'library', tmp / 'exercises', tmp / 'anki', tmp / 'tray', tmp / 'config',
          tmp / 'dict', tmp / 'nocorpus', tmp / 'nomt'):
    d.mkdir(parents=True, exist_ok=True)
os.symlink(str(REPO / 'lib'), str(root / 'lib'))
os.symlink(str(REPO / 'youtube' / 'lib'), str(root / 'youtube' / 'lib'))
def dictionary(path, rows):
    c = lookup.create(path)
    for head, pos, sense, forms, *tr in rows:
        cur = c.execute("INSERT INTO entry (headword, translit, pos, sense, sense_tags) VALUES (?,?,?,?,?)",
                        (head, (tr or [""])[0], pos, sense, ""))
        for f in [head] + forms:
            f, roman, note = (f, "", "") if isinstance(f, str) else f
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (f, cur.lastrowid, note, roman))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("lang", "ar"), ("source", "a fixture"), ("licence", "none")])
    c.commit(); c.close()
dictionary(str(tmp / 'dict' / 'ar.db'), [("كتب", "verb", "to write", ["يكتب"]), ("وقت", "noun", "time", []),
                                        ("قلب", "noun", "heart", [], "qalb"),
                                        ("كتاب", "noun", "book", [["كتابا", "kitāban", "accusative indefinite singular"]], "kitāb")])
dictionary(str(tmp / 'dict' / 'ar.egy.db'), [("دلوقتي", "adv", "now", [])])
# e) two small corpora of translated sentences: standard Arabic's and Egyptian's (corpus/ar.egy-en.db)
import corpus
def sentences(path, rows):
    c = corpus.create(path)
    df = {}
    for s, d in rows:
        pid = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", (s, d)).lastrowid
        for w in corpus.words_of('ar', s):
            c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (w, pid))
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("pairs", str(len(rows))),
                  ("source", "Tatoeba (tatoeba.org)"), ("licence", "CC BY 2.0 FR")])
    c.commit(); c.close()
fill = [("الولد في البيت", "The boy is at home."), ("القطة نائمة", "The cat sleeps."),
        ("البحر كبير", "The sea is big."), ("أنا أحب الشاي", "I like tea.")]
(tmp / 'corpus').mkdir()
sentences(str(tmp / 'corpus' / 'ar-en.db'), [("هيكتب الرسالة غدا", "STANDARD: he will write the letter tomorrow.")] + fill)
sentences(str(tmp / 'corpus' / 'ar.egy-en.db'), [("انا مشغول دلوقتي", "EGYPTIAN: I'm busy now.")] + fill)
out = {}
vid = 'aR5nJ3xW7yZ'
d = root / 'youtube' / 'videos' / 'arabic' / vid
shutil.copytree(str(REPO / 'tests/fixtures/videos/arabic' / vid), str(d))
ann = annwrite.read(str(d))
first = len(ann['segments'])
last = max(sg['start'] for sg in ann['segments'])
for k in range(2):
    ann['segments'].append({'start': last + 2 * (k + 1), 'text': text, 'chunks': [{'fa': text}]})
annwrite.write(str(d), ann)
caps = [{'start': sg['start'], 'text': sg['text'], 'chapter': sg.get('chapter')} for sg in ann['segments']]
(d / 'transcript.txt').write_text(CA.transcript_text(caps), encoding='utf-8')
meta = json.loads((d / 'video.json').read_text(encoding='utf-8'))
meta['duration'] = '9:00'
(d / 'video.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
out['video'] = {'id': vid, 'segs': [first, first + 1], 'json': str(d / 'video.json')}
rel = 'arabic/mini-ar'
b = root / 'books' / rel
shutil.copytree(str(REPO / 'tests/fixtures/books' / rel), str(b), ignore=shutil.ignore_patterns('reader', '.reader-key', 'source'))
for k in (0, 1):
    texwrite.edit_chunk(str(b / 'ch1.tex'), k, {'fa': text, 'tr': '', 'voc': '', 'en': ''})
r = subprocess.run([sys.executable, 'lib/tex2html.py', '--book', str(b)], capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
rdr = b / 'reader'
climb = os.path.relpath(str(REPO), str(rdr)).replace(os.sep, '/') + '/'
for name in os.listdir(str(rdr)):
    if name.endswith('.html'):
        pth = rdr / name
        pth.write_text(pth.read_text(encoding='utf-8').replace(climb, '/'), encoding='utf-8')
out['book'] = {'rel': rel, 'json': str(b / 'book.json')}
# c) a book of a language without varieties
rel2 = 'italian/mini-it'
b2 = root / 'books' / rel2
shutil.copytree(str(REPO / 'tests/fixtures/books' / rel2), str(b2), ignore=shutil.ignore_patterns('reader', '.reader-key', 'source'))
texwrite.edit_chunk(str(b2 / 'ch1.tex'), 0, {'fa': 'la casa', 'tr': '', 'voc': '', 'en': ''})
r = subprocess.run([sys.executable, 'lib/tex2html.py', '--book', str(b2)], capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
for name in os.listdir(str(b2 / 'reader')):
    if name.endswith('.html'):
        pth = b2 / 'reader' / name
        climb2 = os.path.relpath(str(REPO), str(b2 / 'reader')).replace(os.sep, '/') + '/'
        pth.write_text(pth.read_text(encoding='utf-8').replace(climb2, '/'), encoding='utf-8')
dictionary(str(tmp / 'dict' / 'it.db'), [("casa", "noun", "house", [])])
out['other'] = {'rel': rel2}
print(json.dumps(out, ensure_ascii=False))
`;
// serve.main() over the temporary tree, every store in there (the harness of tests/vocline_video.mjs), with the fixture's dictionary
const SERVE = String.raw`
import sys
from pathlib import Path
sys.path[:0] = ['markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests', '.']
tmp, port = Path(sys.argv[1]), sys.argv[2]
import prefs, network, offline
prefs.STORE = str(tmp / 'config' / 'prefs.json')
network.STORE = str(tmp / 'config' / 'network.json')
import latexthemes, latexdraw, texpackages
latexthemes.STORE = str(tmp / 'config' / 'latex.json')
latexdraw.DRAWN = str(tmp / 'latex-drawn')
texpackages.TREE = str(tmp / 'texmf')
offline.DIGESTS = str(tmp / 'config' / 'digests.json')
offline.WHERES = str(tmp / 'config' / 'wheres.json')
import lookup, corpus, getmt
lookup.DICT_DIR = str(tmp / 'dict')
corpus.CORPUS_DIR = str(tmp / 'corpus')
getmt.MT_DIR = str(tmp / 'nomt')
getmt.ENGINE_DIR = str(tmp / 'nomt' / 'engine')
import clips, decks, store
clips.set_dir(tmp / 'tray')
import serve, ytpages
# a variety changed from the panel writes the library page again (a0.6.3, 12.34): into the tree, as
# tests/ar_dialect_everywhere.mjs does -- lib/make_index.py run as a subprocess would write the real books/index.html
import mobile_harness
def write_library(self):
    try:
        mobile_harness.library_page(tmp / 'root')
    except Exception as e:
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    return {"ok": True, "error": ""}
serve.Handler._write_library = write_library
for st in {store, serve.studio.store}:
    st.LIB = tmp / 'library'
    st.set_clips_dir(tmp / 'tray')
decks.set_dir(tmp / 'exercises')
decks.set_clips_dir(tmp / 'tray')
serve.ROOT = str(tmp / 'root')
serve._AtRoot.directory = str(tmp / 'root')
ytpages.VIDEOS = str(tmp / 'root' / 'youtube' / 'videos')
serve.ANKI = ytpages.ANKI = str(tmp / 'anki')
ytpages.INBOX = str(tmp / 'anki' / 'inbox')
sys.argv = ['serve.py', '--http', '--local', port]
serve.main()
`;
// the owner's own files, which nothing here may touch
const OWN = String.raw`
import hashlib, json, os, sys
tmp = sys.argv[1]
out, leaks = {}, []
for top in ('config', 'books', 'youtube/videos', 'tests/fixtures/videos', 'tests/fixtures/books'):
    for d, _, files in os.walk(top):
        if '/reader' in d.replace(os.sep, '/') + '/' and top == 'tests/fixtures/books':
            continue                    # build output, gitignored
        for f in files:
            p = os.path.join(d, f)
            if p.replace(os.sep, '/') in ('config/digests.json', 'config/wheres.json'):
                try:
                    text = open(p, encoding='utf-8').read()
                except OSError:
                    continue
                if tmp in text:
                    leaks.append(p)
                continue
            out[p] = hashlib.md5(open(p, 'rb').read()).hexdigest()
print(json.dumps({'digests': out, 'leaks': leaks}, sort_keys=True))
`;
const ownBefore = JSON.parse(await py(OWN, TMP));

// THE YOUTUBE PLAYER, as the page loads it from https://www.youtube.com/iframe_api
const FAKE_YT = `window.YT = {Player: function (el, o) {
  var t = 0, going = false, self = this;
  window.__yt = {seeks: [], t: function () { return t; }, going: function () { return going; }};
  this.getCurrentTime = function () { return t; };
  this.getDuration = function () { return 400; };
  this.seekTo = function (s) { t = +s || 0; window.__yt.seeks.push(t); };
  this.playVideo = function () { going = true; };
  this.pauseVideo = function () { going = false; };
  this.getPlayerState = function () { return going ? 1 : 2; };
  this.getPlaybackRate = function () { return 1; };
  this.setPlaybackRate = function () {};
  this.mute = function () {}; this.unMute = function () {};
  this.isMuted = function () { return false; };
  setInterval(function () { if (going) t += 0.05; }, 50);
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20);
}};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;


// the cards of one word in the open cloud, as drawn
const CARDS = ([word]) => {
  const dw = [...document.querySelectorAll('#cloud .ddict .dw')].find(d => d.querySelector('.dwd').textContent.trim() === word);
  if (!dw) return null;
  return [...dw.querySelectorAll(':scope > .dhit')].map(h => ({
    head: (h.querySelector('.dhead2') || {textContent: ''}).textContent.trim().split(' ')[0],
    say: (h.querySelector('.dhead2') || {textContent: ''}).textContent.trim().split(' ').slice(1).join(' '),
    note: (h.querySelector('.dnote') || {textContent: ''}).textContent}));
};
// the open cloud's block of translated sentences: its plain line, and each sentence with its "whose · shares" line
const PAIRS = () => {
  const b = document.querySelector('#cloud .dpairs');
  if (!b) return null;
  return {note: (b.querySelector('.dpvar') || {textContent: ''}).textContent,
          pairs: [...b.querySelectorAll('.dpair')].map(p => ({
            dst: p.querySelector('.pdst').textContent.split(':')[0],
            why: (p.querySelector('.pwhy') || {textContent: ''}).textContent}))};
};
const ROW = () => {
  const r = document.querySelector('#cloud .ddict .dvariety select');
  return r ? {value: r.value, options: [...r.options].map(o => o.textContent)} : null;
};

const errors = [];
let hub = null, browser = null;
const log = [];
try {
  const B0 = JSON.parse((await py(BUILD, TMP, SENTENCE)).trim().split('\n').pop());
  const port = freePort();
  hub = new Deno.Command(PY, {args: ['-c', SERVE, TMP, String(port)], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
  drain(hub.stdout, log); drain(hub.stderr, log);
  const B = `http://127.0.0.1:${port}`;
  {
    const t = Date.now();
    for (;;) {
      try { const r = await fetch(B + '/clips/api/status'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
      if (Date.now() - t > 60000) throw Error('the hub did not start:\n' + log.join(''));
      await sleep(250);
    }
  }
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  const context = await browser.newContext({viewport: {width: 1280, height: 900}, serviceWorkers: 'block'});
  await context.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => {
    if (route.request().url() === 'https://www.youtube.com/iframe_api')
      return route.fulfill({contentType: 'text/javascript', body: FAKE_YT});
    return route.abort();
  });
  const varietyAsks = [];
  const watch = (page, name) => {
    page.on('pageerror', e => errors.push(name + ' pageerror: ' + e.message));
    page.on('response', r => {
      const u = new URL(r.url());
      if (u.host !== `127.0.0.1:${port}` || r.status() < 400) return;
      if (r.status() === 404 && r.request().method() === 'GET' &&
          (/\/mt\//.test(u.pathname) || /waveform\.json$|timings\.json$|favicon/.test(u.pathname))) return;
      errors.push(name + ' ' + r.status() + ' ' + r.request().method() + ' ' + u.pathname);
    });
    page.on('request', r => { if (/(__variety|\/youtube\/api\/variety)$/.test(new URL(r.url()).pathname)) varietyAsks.push(name); });
  };
  const waitLooked = page => page.waitForFunction(() => {
    const c = document.querySelector('#cloud');
    return c && !c.hidden && c.querySelector('.ddict .dw') && !c.querySelector('.dwait');
  }, null, {timeout: 15000});
  const readJson = async p => JSON.parse(await Deno.readTextFile(p));

  /* ---------------- a) the reader ---------------- */
  console.log('\na) the book reader');
  const reader = await context.newPage();
  watch(reader, 'reader');
  await reader.goto(`${B}/books/${B0.book.rel}/reader/`);
  await reader.waitForFunction(() => typeof DICT !== "undefined" && DICT.ready && DICT.words);
  await reader.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  const hoverChunk = async n => {
    await reader.mouse.move(1, 1);
    await reader.evaluate(() => { const c = document.querySelector('#cloud'); if (c) c.hidden = true; });
    await reader.locator(`.p1 [data-c="${n}"]`).first().hover();
    await reader.waitForFunction(k => cloudC === k && !document.querySelector('#cloud').hidden, n);
    await waitLooked(reader);
  };
  await hoverChunk(0);
  const row = await until(() => reader.evaluate(ROW), 'the variety row in the reader\'s dictionary block');
  eq(row.value, '', 'the row says the standard language at first');
  eq(row.options, ['Modern Standard Arabic', 'Egyptian Arabic', 'Levantine Arabic', 'Gulf Arabic', 'Moroccan Arabic'],
     'and offers the four dialects');
  eq(await reader.evaluate(CARDS, ['دلوقتي']), [], 'read as standard Arabic, دلوقتي is not found');
  eq(await reader.evaluate(CARDS, ['هيكتب']), [], 'and هيكتب finds no verb');
  eq((await reader.evaluate(CARDS, ['قلب'])).map(c => c.say), ['qalb'], 'and قلب is romanised as standard Arabic says it');
  eq((await reader.evaluate(CARDS, ['كتابا'])).map(c => c.say), ['kitāban'], 'and كتابا with its case ending, as standard Arabic writes it');
  eq(await reader.evaluate(PAIRS), {note: '', pairs: [{dst: 'STANDARD', why: 'shares هيكتب'}]},
     'read as standard Arabic, the translated sentences are standard Arabic\'s, unlabelled, and no line about a dialect');
  await reader.locator('#cloud .ddict .dvariety select').hover();   // the pointer on the menu, as a person's
  await reader.selectOption('#cloud .ddict .dvariety select', 'egy');
  await until(() => reader.evaluate(() => /saved/.test(document.querySelector('#cloud .dvariety').textContent)), 'saved');
  eq((await readJson(B0.book.json)).variety, 'egy', 'the choice is written into book.json');
  await hoverChunk(1);
  const now = await reader.evaluate(CARDS, ['دلوقتي']);
  assert(now && now[0].head === 'دلوقتي' && /^ — Egyptian Arabic/.test(now[0].note),
         'the next chunk finds دلوقتي in Egyptian\'s dictionary, and its card says so: ' + JSON.stringify(now));
  const verb = await reader.evaluate(CARDS, ['هيكتب']);
  assert(verb && verb[0].head === 'كتب', 'and هيكتب as كتب, the future\'s ha- taken off: ' + JSON.stringify(verb));
  eq(await reader.evaluate(ROW).then(r => r.value), 'egy', 'the row says Egyptian now');
  // 12.29: the standard dictionary's entry, in a text written in Egyptian, said as Cairo says ق (lib/lang/ar.egy.ipa.json)
  eq((await reader.evaluate(CARDS, ['قلب'])).map(c => c.say), ['ʾalb'], 'and قلب, the standard entry, is romanised as Egyptian says it');
  // a0.6.3 R2: and without its case ending (lib/lang/ar.ipa.json `pausal`, turned on by ar.egy.ipa.json)
  eq((await reader.evaluate(CARDS, ['كتابا'])).map(c => c.say), ['kitāb'], 'and كتابا loses its case ending: kitāb');
  eq(await reader.evaluate(PAIRS), {note: '', pairs: [{dst: 'EGYPTIAN', why: 'Egyptian Arabic · shares دلوقتي'},
                                                      {dst: 'STANDARD', why: 'Modern Standard Arabic · shares هيكتب'}]},
     'the translated sentences: Egyptian\'s first, then standard Arabic\'s, each saying which it is');
  // the chunk editor's sources column: the same sentences, the same labels
  await reader.evaluate(() => { openChunk(1, document.querySelector('.row[data-c="1"]')); sideShow(true); });
  const side = await until(() => reader.evaluate(() => {
    const f = [...document.querySelectorAll('#chsrcbody .spfrom')].map(x => x.textContent);
    return f.length >= 2 ? f : null;
  }), 'the labels in the reader\'s sources column');
  eq(side, ['Egyptian Arabic', 'Modern Standard Arabic'], 'the reader\'s sources column labels each sentence too');
  await reader.evaluate(() => { sideShow(false); closeChunk(); });
  // the variety changed back to standard and to Egyptian again: the chunk already looked up is asked again
  await hoverChunk(0);
  await reader.locator('#cloud .ddict .dvariety select').hover();   // the pointer on the menu, as a person's
  await reader.selectOption('#cloud .ddict .dvariety select', '');
  await until(() => reader.evaluate(() => /saved/.test(document.querySelector('#cloud .dvariety').textContent)), 'saved');
  await hoverChunk(1);
  eq(await reader.evaluate(PAIRS).then(p => p.pairs.map(x => x.why)), ['shares هيكتب'],
     'a chunk looked up under Egyptian is asked again when the variety changes (the reader empties its answers)');
  await reader.locator('#cloud .ddict .dvariety select').hover();   // the pointer on the menu, as a person's
  await reader.selectOption('#cloud .ddict .dvariety select', 'egy');
  await until(() => reader.evaluate(() => /saved/.test(document.querySelector('#cloud .dvariety').textContent)), 'saved');

  /* ---------------- b) the player ---------------- */
  console.log('\nb) the video player');
  const player = await context.newPage();
  watch(player, 'player');
  await player.goto(`${B}/youtube/v/${B0.video.id}/`);
  await player.waitForSelector('#segs .seg .fa .w');
  await player.waitForFunction(() => window.__yt && document.querySelector('#novid').hidden);
  await player.waitForFunction(() => !document.querySelector('#dictmode').hidden);
  if (!(await player.evaluate(() => document.querySelector('#dictmode').classList.contains('on')))) await player.click('#dictmode');
  const hoverSeg = async i => {
    await player.mouse.move(1, 1);
    await player.waitForFunction(() => document.querySelector('#cloud').hidden || document.querySelector('#cloud').classList.contains('editing'));
    const sel = `#segs .seg[data-i="${i}"] .fa .w[data-j="0"]`;
    await player.evaluate(k => {
      const seg = document.querySelector(`#segs .seg[data-i="${k}"]`), r = seg.getBoundingClientRect();
      const top = document.querySelector('#playerwrap').getBoundingClientRect().bottom;
      scrollBy({top: r.top + r.height / 2 - (top + innerHeight) / 2, behavior: 'instant'});
    }, i);
    await sleep(120);
    await player.locator(sel).hover();
    await player.waitForFunction(s => { const cl = document.querySelector('#cloud'), w = document.querySelector(s);
      return !cl.hidden && w && w.classList.contains('hot'); }, sel);
    await waitLooked(player);
  };
  await hoverSeg(B0.video.segs[0]);
  const prow = await until(() => player.evaluate(ROW), 'the variety row in the player\'s dictionary block');
  eq(prow.value, '', 'the player\'s row says the standard language at first');
  eq(await player.evaluate(CARDS, ['دلوقتي']), [], 'and دلوقتي is not found');
  // the pointer goes to the menu, as a person's does: left on the word, a layout shift as the cloud grows puts it over
  // the word's suffix, which is rightly a new hover (its own card, with no variety row) -- seen in a0.7.3's full run
  await player.locator('#cloud .ddict .dvariety select').hover();
  await player.selectOption('#cloud .ddict .dvariety select', 'egy');
  // the cloud redraws when the word under the pointer changes, and its variety row comes a moment after the block:
  // a read in between finds no row, which is a poll to repeat, not an answer (a0.7.3: once seen in a full run)
  await until(() => player.evaluate(() => /saved/.test((document.querySelector('#cloud .dvariety') || {}).textContent || '')),
    'saved', 15000).catch(async e => {
    console.log('the cloud when "saved" was not seen:', await player.evaluate(() => {
      const c = document.querySelector('#cloud');
      return {hidden: c.hidden, rows: c.querySelectorAll('.dvariety').length, text: c.textContent.slice(0, 200)};
    }));
    throw e;
  });
  eq((await readJson(B0.video.json)).variety, 'egy', 'the choice is written into video.json');
  await hoverSeg(B0.video.segs[1]);
  const pnow = await player.evaluate(CARDS, ['دلوقتي']);
  assert(pnow && pnow[0].head === 'دلوقتي' && /Egyptian Arabic/.test(pnow[0].note),
         'the next caption finds دلوقتي in Egyptian\'s dictionary: ' + JSON.stringify(pnow));
  eq((await player.evaluate(CARDS, ['قلب'])).map(c => c.say), ['ʾalb'], 'and قلب is romanised as Egyptian says it in the player too');
  eq((await player.evaluate(CARDS, ['كتابا'])).map(c => c.say), ['kitāb'], 'and كتابا without its case ending in the player too');
  eq(await player.evaluate(PAIRS), {note: '', pairs: [{dst: 'EGYPTIAN', why: 'Egyptian Arabic · shares دلوقتي'},
                                                      {dst: 'STANDARD', why: 'Modern Standard Arabic · shares هيكتب'}]},
     'the player\'s translated sentences: Egyptian\'s first, then standard Arabic\'s, each saying which it is');
  // the phrase editor's sources column
  await player.click('#cloud .mkedit');
  // the editor opens once its sync lease is held (a0.7.0, lib/syncpage.js), a moment after the press: wait for it
  // OPEN, as a person does, not for a button the cloud kept from the last time it was open
  await player.waitForSelector('#cloud.editing .esrc');
  // the sources column is remembered open or closed (yt_side): open it only if it is not open already,
  // since a press on an open one closes it and leaves its lookup for nobody
  if (!(await player.evaluate(() => document.querySelector('#cloud .esrc').classList.contains('on')))) await player.click('#cloud .esrc');
  const pside = await until(() => player.evaluate(() => {
    const f = [...document.querySelectorAll('#cloud .esrcbody .spfrom')].map(x => x.textContent);
    return f.length >= 2 ? f : null;
  }), 'the labels in the player\'s sources column');
  eq(pside, ['Egyptian Arabic', 'Modern Standard Arabic'], 'the player\'s sources column labels each sentence too');
  await player.click('#cloud .ecancel');
  // A DIALECT WHOSE SENTENCES ARE NOT HERE says so plainly: Levantine is offered (Tatoeba has enough), Gulf is not
  const choose = async key => {
    await player.locator('#cloud .ddict .dvariety select').hover();   // the pointer on the menu, as a person's
    await player.selectOption('#cloud .ddict .dvariety select', key);
    await until(() => player.evaluate(() => /saved/.test(document.querySelector('#cloud .dvariety').textContent)), 'saved ' + key);
  };
  await hoverSeg(B0.video.segs[0]);
  await choose('lev');
  await hoverSeg(B0.video.segs[1]);
  eq(await player.evaluate(PAIRS), {
    note: 'no sentences translated from Levantine Arabic here yet: Settings → Reading help gets Tatoeba’s 321 — ' +
          'the sentences here are Modern Standard Arabic’s',
    pairs: [{dst: 'STANDARD', why: 'Modern Standard Arabic · shares هيكتب'}]},
    'Levantine, not downloaded: the plain line says where to get it, and the standard sentences say whose they are');
  await choose('gulf');
  await hoverSeg(B0.video.segs[0]);
  eq(await player.evaluate(PAIRS).then(p => p.note),
     'no translated sentences for Gulf Arabic yet: Tatoeba has only 81 translated into English, too few to offer — ' +
     'the sentences here are Modern Standard Arabic’s', 'Gulf: the plain line says Tatoeba has too few');
  await player.click('#cloud .mkedit');
  // the editor opens once its sync lease is held (a0.7.0, lib/syncpage.js), a moment after the press: wait for it
  // OPEN, as a person does, not for a button the cloud kept from the last time it was open
  await player.waitForSelector('#cloud.editing .esrc');
  // the sources column is remembered open or closed (yt_side): open it only if it is not open already,
  // since a press on an open one closes it and leaves its lookup for nobody
  if (!(await player.evaluate(() => document.querySelector('#cloud .esrc').classList.contains('on')))) await player.click('#cloud .esrc');
  const gnote = await until(() => player.evaluate(() => (document.querySelector('#cloud .esrcbody .spvar') || {}).textContent),
                            'the plain line in the sources column');
  assert(/^no translated sentences for Gulf Arabic yet/.test(gnote), 'and the sources column says it too: ' + gnote);
  await player.click('#cloud .ecancel');
  await hoverSeg(B0.video.segs[1]);
  await player.locator('#cloud .ddict .dvariety select').hover();   // the pointer on the menu, as a person's
  await player.selectOption('#cloud .ddict .dvariety select', '');
  await until(() => player.evaluate(() => /saved/.test(document.querySelector('#cloud .dvariety').textContent)), 'saved again');
  assert(!('variety' in (await readJson(B0.video.json))), 'the standard language again takes `variety` out of video.json');

  /* ---------------- c) a language without varieties ---------------- */
  console.log('\nc) a language without varieties');
  const before = varietyAsks.length;
  const other = await context.newPage();
  watch(other, 'italian reader');
  await other.goto(`${B}/books/${B0.other.rel}/reader/`);
  await other.waitForFunction(() => typeof DICT !== "undefined" && DICT.ready && DICT.words);
  await other.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  await other.locator('.p1 [data-c="0"]').first().hover();
  await other.waitForFunction(() => !document.querySelector('#cloud').hidden && document.querySelector('#cloud .ddict'));
  await sleep(400);
  eq(await other.evaluate(ROW), null, 'an Italian reader shows no variety row');
  eq(varietyAsks.length, before, 'and asks nothing about varieties');

  /* ---------------- e) the reading help ---------------- */
  console.log('\ne) Settings → Reading help: a row per dialect\'s translated sentences');
  const help = await context.newPage();
  watch(help, 'reading help');
  await help.goto(`${B}/settings/reading-help/`);
  const ROWS = () => Object.fromEntries(['egy', 'lev', 'gulf', 'mor'].map(k => {
    const r = document.querySelector(`[data-row="corpus:ar.${k}-en"]`);
    return [k, r ? r.textContent.replace(/\s+/g, ' ') : null];
  }));
  let rows = await until(async () => { const r = await help.evaluate(ROWS); return r.egy ? r : null; }, 'the dialect rows', 15000)
    .catch(async () => {
      // Arabic's card closed: opened from its one line, as a person does
      await help.locator('button', {hasText: 'Open'}).filter({has: help.locator('xpath=..')}).first().click().catch(() => {});
      return until(async () => { const r = await help.evaluate(ROWS); return r.egy ? r : null; }, 'the dialect rows, its card opened');
    });
  assert(/Sentences people translated · Egyptian Arabic/.test(rows.egy) && /Installed/.test(rows.egy) && /5 sentence pairs/.test(rows.egy),
         'Egyptian\'s sentences: their own row, installed: ' + rows.egy);
  // 36 MB: the English DETAILED export (numbers and authors, a0.8.0), no longer the plain 25 MB one,
  // and the 0.84 MB export of who speaks which language natively (the sentences nobody translated, 5.1)
  assert(/Levantine Arabic/.test(rows.lev) && /Get it/.test(rows.lev) && /36 MB to download/.test(rows.lev),
         'Levantine\'s: offered, its size said before it starts: ' + rows.lev);
  assert(/Too few yet/.test(rows.gulf) && /only 81 sentences in Gulf Arabic/.test(rows.gulf) && !/Get it/.test(rows.gulf),
         'Gulf\'s: too few, no button, and why: ' + rows.gulf);
  assert(/Too few yet/.test(rows.mor) && /only 76/.test(rows.mor), 'Moroccan\'s: too few: ' + rows.mor);

  /* ---------------- d) ---------------- */
  console.log('\nd) what the pages and the hub said');
  assert(!errors.length, 'no page threw or had a request refused: ' + errors.join('; '));
  assert(!/Traceback/.test(log.join('')), 'no traceback in the hub\'s log');
  const ownAfter = JSON.parse(await py(OWN, TMP));
  eq(ownAfter.digests, ownBefore.digests, 'the owner\'s config/, books/, youtube/videos/ and the fixtures are untouched');
  console.log(`\nar_dialect_panel: ${passed} checks passed`);
} finally {
  if (errors.length) console.log('what the pages said:\n  ' + errors.join('\n  '));
  if (browser) await browser.close();
  if (hub) { try { hub.kill('SIGTERM'); await hub.status; } catch (_) {} }
  if (!Deno.env.get('PARSEH_KEEP')) await Deno.remove(TMP, {recursive: true}).catch(() => {});
  else console.log('kept ' + TMP);
}
