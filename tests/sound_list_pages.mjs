// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, done, sleep } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/sound_list_pages.mjs
//      SOUND_SHOTS=<dir> saves the pictures (the source mark in every place, the Reading help row in its states)
//
// A LIST OF SOUNDS ON THE PAGES (a0.8.5, more Persian sounds): KaamelDict, a list of how Persian words are said with no
// meanings, fills the sound of a word Parseh's dictionary does not hold. Driven on the REAL hub, serve.main() over a
// temporary tree (every store in there): the colloquial fixture's small dictionary, and a small KaamelDict built from a
// CSV in the list's own format by lib/soundlist.py (nothing fetched). The sentence «او با ادوارد در حیفا مهر زد.» is a
// chunk of a book and a caption of a video. Every action is the page's own.
//
//  a) the book reader's cloud: ادوارد and حیفا have the list's sound, with ONE mark, "sound from KaamelDict", upright
//     (never the guess's italic), and a line that says the dictionary has no meaning; مهر has two sounds, the other
//     offered ("or …"); در, which nothing holds, says only that it has no meaning
//  b) the video player's cloud: the same, drawn by the same function
//  c) the phone's sheet (390 and 320) over the reader: the same block, inside the screen
//  d) the Reading help page: the list's row, here, its credit; Remove takes it away and the row says it is not here; the
//     reader's cloud then shows no list sound
//  e) light and dark; no page threw, logged an error or had a request refused; the owner's files as they were
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('SOUND_SHOTS') || '';
const td = new TextDecoder();
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
async function py(code, ...args) {
  const r = await run(PY, ['-c', code, ...args]);
  if (r.code) throw Error(r.err || r.out);
  return r.out;
}
const SENT = 'او با ادوارد در حیفا مهر زد.';

const BUILD = String.raw`
import json, os, shutil, subprocess, sys
from pathlib import Path
REPO = Path(os.getcwd())
sys.path[:0] = ['youtube/lib', 'lib', 'tests']
import annwrite, check_annotations as CA, texwrite
import fa_colloquial_dict as fd
tmp = Path(sys.argv[1])
SENT = sys.argv[2]
root = tmp / 'root'
for d in (root / 'youtube' / 'videos', tmp / 'library', tmp / 'exercises', tmp / 'anki', tmp / 'tray', tmp / 'config',
          tmp / 'dict', tmp / 'nocorpus', tmp / 'nomt'):
    d.mkdir(parents=True, exist_ok=True)
os.symlink(str(REPO / 'lib'), str(root / 'lib'))
os.symlink(str(REPO / 'youtube' / 'lib'), str(root / 'youtube' / 'lib'))
fd.build(str(tmp / 'dict' / 'fa.db'))
# THE LIST, built by Parseh's own builder from a CSV in KaamelDict's format (nothing fetched)
import lookup, soundlist
lookup.DICT_DIR = str(tmp / 'dict')
import glosslexicon, glosscorpus   # the compiled lexicon (a0.8.7) in the tree, never the checkout's lexicon/
glosslexicon.LEXICON_DIR = glosscorpus.LEXICON_DIR = str(tmp / 'lexicon')
CSV = "\n".join([
    "grapheme,phoneme,nodiff,POS,prob",
    'ادوارد,"[(\'?\', \'e\', \'d\', \'v\', \'A\', \'r\', \'d\')]",False,[],[]',
    'حیفا,"[(\'h\', \'a\', \'i\', \'f\', \'A\')]",False,[],[]',
    'مهر,"[(\'m\', \'e\', \'h\', \'r\'), (\'m\', \'o\', \'h\', \'r\')]",False,"[\'NOUN\', \'NOUN\']",[]',
]) + "\n"
with open(soundlist._download("fa.kaamel"), "w", encoding="utf-8") as fh:
    fh.write(CSV)
soundlist.build("fa.kaamel", say=lambda *_: None)
out = {}
vid = 'fA6bK2mQ8sT'
d = root / 'youtube' / 'videos' / 'persian' / vid
shutil.copytree(str(REPO / 'tests/fixtures/videos/persian' / vid), str(d))
ann = annwrite.read(str(d))
first = len(ann['segments'])
last = max(sg['start'] for sg in ann['segments'])
ann['segments'].append({'start': last + 2, 'text': SENT, 'chunks': [{'fa': SENT}]})
# the Vocabulary list's words whose line gives no romanisation, on a caption of their own (f)
ann['segments'].append({'start': last + 4, 'text': 'ادوارد در حیفا', 'chunks': [{'fa': 'ادوارد در حیفا', 'tr': 'edvārd dar hayfā',
                        'voc': r'\dw{ادوارد}{} Edward; \dw{حیفا}{} Haifa', 'en': 'Edward in Haifa'}]})
annwrite.write(str(d), ann)
caps = [{'start': sg['start'], 'text': sg['text'], 'chapter': sg.get('chapter')} for sg in ann['segments']]
(d / 'transcript.txt').write_text(CA.transcript_text(caps), encoding='utf-8')
meta = json.loads((d / 'video.json').read_text(encoding='utf-8'))
meta['duration'] = '9:00'
(d / 'video.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
out['video'] = {'id': vid, 'seg': first}
rel = 'persian/mini-fa'
b = root / 'books' / rel
shutil.copytree(str(REPO / 'tests/fixtures/books' / rel), str(b), ignore=shutil.ignore_patterns('reader', '.reader-key', 'source'))
texwrite.edit_chunk(str(b / 'ch1.tex'), 120, {'fa': SENT, 'tr': '', 'voc': '', 'en': ''})
# the Vocabulary list's words whose line gives no romanisation: on the chunk before, glossed (f)
texwrite.edit_chunk(str(b / 'ch1.tex'), 119, {'fa': 'ادوارد در حیفا', 'tr': 'edvārd dar hayfā',
                                               'voc': r'\dw{ادوارد}{} Edward; \dw{حیفا}{} Haifa', 'en': 'Edward in Haifa'})
r = subprocess.run([sys.executable, 'lib/tex2html.py', '--book', str(b)], capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
rdr = b / 'reader'
climb = os.path.relpath(str(REPO), str(rdr)).replace(os.sep, '/') + '/'
for name in os.listdir(str(rdr)):
    if name.endswith('.html'):
        pth = rdr / name
        pth.write_text(pth.read_text(encoding='utf-8').replace(climb, '/'), encoding='utf-8')
out['book'] = {'rel': rel, 'chunk': 120}
print(json.dumps(out, ensure_ascii=False))
`;
const SERVE = String.raw`
import sys
from pathlib import Path
sys.path[:0] = ['markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', '.']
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
import glosslexicon, glosscorpus   # the compiled lexicon (a0.8.7) in the tree, never the checkout's lexicon/
glosslexicon.LEXICON_DIR = glosscorpus.LEXICON_DIR = str(tmp / 'lexicon')
corpus.CORPUS_DIR = str(tmp / 'nocorpus')
getmt.MT_DIR = str(tmp / 'nomt')
getmt.ENGINE_DIR = str(tmp / 'nomt' / 'engine')
import translators, getsyn          # no translator: every module that names mt/ points at nomt
translators.MT_DIR = str(tmp / 'nomt')
getsyn.MT_DIR = str(tmp / 'nomt')
getsyn.OUT = str(tmp / 'nomt' / 'synonyms.en.json')
import clips, decks, store
clips.set_dir(tmp / 'tray')
import serve, ytpages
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
import os as _o, sys as _s; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(serve.__file__)), 'tests', 'lib')); import stores; stores.point(__import__("pathlib").Path(str(tmp)))  # every store in the tree (tests/lib/stores.py)
serve.main()
`;
const OWN = String.raw`
import hashlib, json, os
out = {}
for top in ('config', 'books', 'youtube/videos', 'dict'):
    for d, _, files in os.walk(top):
        for f in files:
            p = os.path.join(d, f)
            if p.replace(os.sep, '/') in ('config/digests.json', 'config/wheres.json'):
                continue
            out[p] = hashlib.md5(open(p, 'rb').read()).hexdigest()
print(json.dumps(out, sort_keys=True))
`;
const ownBefore = await py(OWN);
const FAKE_YT = `window.YT = {Player: function (el, o) {
  var t = 0, going = false, self = this;
  window.__yt = {seeks: [], t: function () { return t; }, going: function () { return going; }};
  this.getCurrentTime = function () { return t; }; this.getDuration = function () { return 400; };
  this.seekTo = function (s) { t = +s || 0; }; this.playVideo = function () { going = true; };
  this.pauseVideo = function () { going = false; }; this.getPlayerState = function () { return going ? 1 : 2; };
  this.getPlaybackRate = function () { return 1; }; this.setPlaybackRate = function () {};
  this.mute = function () {}; this.unMute = function () {}; this.isMuted = function () { return false; };
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20);
}};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;

// a word's row in the open cloud (or the phone's sheet), as drawn
const READ = ([word, where]) => {
  const n = s => String(s || '').replace(/[‌‍]/g, '').replace(/\s+/g, ' ').trim();
  const dw = [...document.querySelectorAll(where + ' .dw')].find(d => n((d.querySelector('.dwd') || {}).textContent) === n(word));
  if (!dw) return {found: false, words: [...document.querySelectorAll(where + ' .dw .dwd')].map(x => n(x.textContent))};
  const mark = dw.querySelector('.p-src');
  const ms = mark ? getComputedStyle(mark) : null;
  const r = mark ? mark.getBoundingClientRect() : null;
  return {found: true, text: n(dw.textContent), mark: mark ? n(mark.textContent) : null,
          markItalic: ms ? ms.fontStyle : null, markColor: ms ? ms.color : null,
          markIn: r ? (r.left >= -0.5 && r.right <= innerWidth + 0.5) : null,
          markPx: ms ? parseFloat(ms.fontSize) : null, bdi: !!dw.querySelector('.dnomean bdi'),
          hits: dw.querySelectorAll('.dhit').length};
};

const errors = [];
let hub = null, browser = null;
// SERVE as the launcher's harness: a file of its own, in a folder of its own (the harness's folder goes first on sys.path)
const bootDir = await Deno.makeTempDir({dir: Deno.env.get('TMPDIR') || '/tmp', prefix: 'parseh-sounds-boot-'});
await Deno.writeTextFile(bootDir + '/serve_sounds.py', SERVE);
try {
  let B0 = null;
  hub = await startServer({harness: bootDir + '/serve_sounds.py', args: ['{tree}', '{port}'], ready: '/clips/api/status',
                           build: async tree => { B0 = JSON.parse((await py(BUILD, tree, SENT)).trim().split('\n').pop()); }});
  const TMP = hub.tree, B = hub.base, port = hub.port;
  const log = {join: () => hub.log()};
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  const newContext = async (opts = {}, mode = '') => {
    const ctx = await browser.newContext(Object.assign({viewport: {width: 1280, height: 900}, serviceWorkers: 'block'}, opts));
    if (mode) await ctx.addCookies([{name: 'parseh_mode', value: mode, url: B}]);
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => {
      if (route.request().url() === 'https://www.youtube.com/iframe_api')
        return route.fulfill({contentType: 'text/javascript', body: FAKE_YT});
      return route.abort();
    });
    return ctx;
  };
  const optional = (status, method, path) => status === 404 && method === 'GET' &&
    (/^\/mt\/[^/]+\/meta\.json$/.test(path) || /waveform\.json$/.test(path) || /timings\.json$/.test(path) || path === '/favicon.ico');
  function watch(page, name) {
    page.on('pageerror', e => errors.push(name + ' pageerror: ' + e.message));
    page.on('response', r => {
      const u = new URL(r.url());
      if (u.host !== `127.0.0.1:${port}` || r.status() < 400) return;
      if (!optional(r.status(), r.request().method(), u.pathname)) errors.push(name + ' ' + r.status() + ' ' + r.request().method() + ' ' + u.pathname);
    });
    page.on('console', m => {
      if (m.type() !== 'error') return;
      if (/^Failed to load resource/.test(m.text())) return;
      errors.push(name + ' console: ' + m.text());
    });
  }
  const shot = async (loc, name) => { if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await loc.screenshot({path: `${SHOTS}/${name}.png`}); } };
  const waitLooked = (page, where = '#cloud') => page.waitForFunction(w => {
    const c = document.querySelector(w);
    return c && !c.hidden && c.querySelector('.dw') && !c.querySelector('.dwait');
  }, where, {timeout: 15000});
  const holds = (where, got, tag) => {
    const e = got.edvard, h = got.haifa, m = got.mehr, d = got.dar;
    assert(e.found && e.hits === 0 && /edvārd/.test(e.text), `${tag}: ادوارد has the list's sound: ${e.text}`);
    assert(e.mark === 'sound from KaamelDict', `${tag}: ONE mark, "sound from KaamelDict": ${e.mark}`);
    assert(e.markItalic === 'normal', `${tag}: the mark is upright, never the guess's italic`);
    assert(e.markIn, `${tag}: the mark inside the screen`);
    assert(/no meaning/.test(e.text), `${tag}: it says the dictionary gives no meaning`);
    assert(e.bdi, `${tag}: each form tried apart from the bracket (<bdi>)`);
    assert(e.markPx >= 11.4, `${tag}: the mark at least 11.5 px: ${e.markPx}`);
    assert(h.found && /hayfā/.test(h.text) && h.mark === 'sound from KaamelDict', `${tag}: حیفا hayfā, the mark`);
    assert(m.found && /mehr/.test(m.text) && /mohr/.test(m.text), `${tag}: مهر mehr, mohr offered: ${m.text}`);
    assert(d.found && !d.mark && /not found|no meaning/.test(d.text), `${tag}: در, which nothing holds, no mark: ${d.text}`);
  };
  const readAll = async (page, where) => ({
    edvard: await page.evaluate(READ, ['ادوارد', where]), haifa: await page.evaluate(READ, ['حیفا', where]),
    mehr: await page.evaluate(READ, ['مهر', where]), dar: await page.evaluate(READ, ['در', where])});

  /* ---------------- a) the book reader ---------------- */
  for (const theme of ['light', 'dark']) {
    console.log(`\na) the book reader, ${theme}`);
    const ctx = await newContext({colorScheme: theme});
    const reader = await ctx.newPage();
    watch(reader, 'reader-' + theme);
    await reader.goto(`${B}/books/${B0.book.rel}/reader/`);
    await reader.waitForFunction(() => typeof DICT !== 'undefined' && DICT.ready && DICT.words);
    await reader.evaluate(t => { Parseh.theme.set(t); setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); }, theme);
    await reader.locator(`.p1 [data-c="${B0.book.chunk}"]`).first().hover();
    await reader.waitForFunction(n => cloudC === n && !document.querySelector('#cloud').hidden, B0.book.chunk);
    await waitLooked(reader);
    const got = await readAll(reader, '#cloud');
    console.log('  RAW ' + JSON.stringify(got));
    holds('#cloud', got, `reader ${theme}`);
    await shot(reader.locator('#cloud'), `reader-1280-${theme}-cloud`);
    await ctx.close();
  }

  /* ---------------- b) the video player ---------------- */
  for (const theme of ['light', 'dark']) {
    console.log(`\nb) the video player, ${theme}`);
    const ctx = await newContext({colorScheme: theme});
    const player = await ctx.newPage();
    watch(player, 'player-' + theme);
    await player.goto(`${B}/youtube/v/${B0.video.id}/`);
    await player.waitForSelector('#segs .seg .fa .w');
    await player.evaluate(t => Parseh.theme.set(t), theme);
    await player.waitForFunction(() => !document.querySelector('#dictmode').hidden);
    if (!(await player.evaluate(() => document.querySelector('#dictmode').classList.contains('on')))) await player.click('#dictmode');
    const sel = `#segs .seg[data-i="${B0.video.seg}"] .fa .w[data-j="0"]`;
    await player.evaluate(i => document.querySelector(`#segs .seg[data-i="${i}"]`).scrollIntoView({block: 'center'}), B0.video.seg);
    await sleep(150);
    await player.locator(sel).hover();
    await player.waitForFunction(s => { const cl = document.querySelector('#cloud'), w = document.querySelector(s);
      return !cl.hidden && w && w.classList.contains('hot'); }, sel);
    await waitLooked(player);
    const got = await readAll(player, '#cloud');
    console.log('  RAW ' + JSON.stringify(got));
    holds('#cloud', got, `player ${theme}`);
    await shot(player.locator('#cloud'), `player-1280-${theme}-cloud`);
    await ctx.close();
  }

  /* ---------------- c) the phone's sheet over the reader ---------------- */
  for (const width of [390, 320]) for (const theme of ['light', 'dark']) {
    console.log(`\nc) the phone's sheet, ${width} px, ${theme}`);
    const ctx = await newContext({viewport: {width, height: 800}, isMobile: true, hasTouch: true, colorScheme: theme}, 'mobile');
    const page = await ctx.newPage();
    watch(page, `phone-${width}-${theme}`);
    await page.goto(`${B}/books/${B0.book.rel}/reader/`);
    await page.waitForFunction(() => typeof DICT !== 'undefined' && DICT.ready && DICT.words);
    await page.evaluate(t => { Parseh.theme.set(t); setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); }, theme);
    await page.evaluate(n => { const el = document.querySelector(`.p1 [data-c="${n}"]`); el.scrollIntoView({block: 'center'}); el.click(); }, B0.book.chunk);
    const where = await page.waitForFunction(() => {
      for (const s of ['.m-dsheet']) { const e = document.querySelector(s);
        if (e && !e.hidden && e.getClientRects().length && e.querySelector('.dw') && !e.querySelector('.dwait')) return s; }
      return '';
    }, null, {timeout: 15000}).then(h => h.jsonValue());
    const got = await readAll(page, where);
    console.log('  RAW ' + where + ' ' + JSON.stringify(got));
    holds(where, got, `phone ${width} ${theme}`);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    assert(!wide, `phone ${width} ${theme}: nothing wider than the screen`);
    await page.evaluate(s => { const e = [...document.querySelectorAll(s + ' .dw')].find(d => /ادوارد/.test(d.textContent)); e && e.scrollIntoView({block: 'center'}); }, where);
    await shot(page, `phone-${width}-${theme}-sheet`);
    await ctx.close();
  }

  /* ---------------- f) the Vocabulary list: a word whose line gives no sound takes the look-up's, marked ---------------- */
  // (\dw{ادوارد}{}: the book's line gives no romanisation; the list asks the look-up ONCE, after it is drawn, with its
  // own deadline; away from the computer the list is drawn as it was, nothing said)
  const vocabRow = (page, w) => page.evaluate(w => {
    const li = [...document.querySelectorAll('.vocab-wrap .vr-head, .vocab-wrap li')].find(x => (x.querySelector('.vr-w') || {}).textContent === w);
    if (!li) return null;
    const m = li.querySelector('.vr-looked .p-src'), s = m && getComputedStyle(m);
    return {rom: (li.querySelector('.vr-looked .vr-rom') || {}).textContent || '', mark: m && m.textContent,
            italic: s && s.fontStyle, px: s && parseFloat(s.fontSize), text: li.textContent.replace(/\s+/g, ' ')};
  }, w);
  const openVocab = async page => {
    await page.click('.vocab-btn');
    await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel', {timeout: 15000});
  };
  for (const [what, theme, away] of [['book', 'light', false], ['book', 'dark', false], ['video', 'light', false],
                                     ['video', 'dark', false], ['book', 'light', true], ['video', 'light', true]]) {
    const tag = `${what} ${theme}${away ? ', away from the computer' : ''}`;
    console.log(`\nf) the Vocabulary list, ${tag}`);
    const ctx = await newContext({colorScheme: theme});
    const page = await ctx.newPage();
    watch(page, 'vocab-' + tag);
    const asked = [];
    page.on('request', r => { if (/__lookup|\/api\/lookup/.test(r.url()) && /sounds/.test(r.postData() || '')) asked.push(r.url()); });
    if (away) await page.route(/__lookup|\/api\/lookup/, r => r.request().method() === 'POST' && /sounds/.test(r.request().postData() || '') ? r.abort('internetdisconnected') : r.continue());
    if (what === 'book') {
      await page.goto(`${B}/books/${B0.book.rel}/reader/`);
      await page.waitForFunction(() => window.ParsehVocabReader && ParsehVocabReader.panel, null, {timeout: 25000});
    } else {
      await page.goto(`${B}/youtube/v/${B0.video.id}/`);
      await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.vocab && ParsehPlayer.vocab.panel(), null, {timeout: 30000});
    }
    await page.evaluate(t => window.Parseh && Parseh.theme && Parseh.theme.set(t), theme);
    await sleep(400);
    if (await page.$('.pf-bar')) await page.click('.pf-stay').catch(() => {});
    await openVocab(page);
    // (Whole video draws another list, which asks once for its own words: counted from there)
    if (what === 'video') { const whole = page.locator('.vocab-wrap button', {hasText: /^Whole video$/}); if (await whole.count()) { await sleep(800); asked.length = 0; await whole.first().click(); } }
    await page.waitForFunction(() => [...document.querySelectorAll('.vocab-wrap .vr-w')].some(x => x.textContent === 'ادوارد'), null, {timeout: 15000});
    if (!away) await page.waitForFunction(() => !!document.querySelector('.vocab-wrap .vr-looked'), null, {timeout: 15000});
    else await sleep(1500);   // the list away: nothing marks the rows looked up, so the one request is given this long to be made
    const e = await vocabRow(page, 'ادوارد'), h = await vocabRow(page, 'حیفا');
    console.log('  RAW ' + JSON.stringify({e, h, asked: asked.length}));
    assert(asked.length === 1, `vocab ${tag}: ONE request for the words' sounds (${asked.length})`);
    if (!away) {
      assert(e && e.rom === 'edvārd' && e.mark === 'sound from KaamelDict' && e.italic === 'normal' && e.px >= 11.4,
             `vocab ${tag}: ادوارد edvārd, the one mark, upright`);
      assert(h && h.rom === 'hayfā' && h.mark === 'sound from KaamelDict', `vocab ${tag}: حیفا hayfā, the mark`);
    } else {
      assert(e && !e.mark && !e.rom, `vocab ${tag}: the list as it was, no sound and no mark: ${e && e.text}`);
    }
    await shot(page.locator('.vocab-wrap .vocab-panel'), `vocab-${what}-${theme}${away ? '-away' : ''}`);
    await ctx.close();
  }

  /* ---------------- d) the Reading help row ---------------- */
  // SOUND_LIST_DB (a built fa.sounds.kaamel.db): the row drawn with the REAL list here, its real size, in place of the
  // small one built above (the pages above are done with it); after Remove the row says the pinned file's size to get
  const REAL = Deno.env.get('SOUND_LIST_DB') || '';
  if (REAL) await Deno.copyFile(REAL, `${TMP}/dict/fa.sounds.kaamel.db`);
  for (const [vw, theme] of [[1280, 'light'], [1280, 'dark'], [390, 'light']]) {
    console.log(`\nd) the Reading help page, ${vw} px, ${theme}: the list here`);
    const ctx = await newContext({viewport: {width: vw, height: 900}, colorScheme: theme});
    const page = await ctx.newPage();
    watch(page, `reading-help-${vw}-${theme}`);
    await page.goto(`${B}/settings/reading-help/`);
    await page.evaluate(t => window.Parseh && Parseh.theme && Parseh.theme.set(t), theme);
    const row = page.locator('.it').filter({hasText: 'KaamelDict'});
    await row.waitFor({timeout: 10000});
    await row.scrollIntoViewIfNeeded();
    const t = (await row.textContent()).replace(/\s+/g, ' ');
    console.log('  RAW the row: ' + t);
    assert(/Sounds of words the dictionary lacks/.test(t) && /KaamelDict/.test(t), `reading help ${vw} ${theme}: the row names the list and what it is`);
    assert(!/</.test(t) && /For example \u2068?اتومبیل\u2069? is said otomobil/.test(t), `reading help ${vw} ${theme}: its example in words, no markup shown`);
    assert(/GPL/.test(t) && /Sharif/.test(t), `reading help ${vw} ${theme}: its credit`);
    assert(/Installed/.test(t), `reading help ${vw} ${theme}: here`);
    await shot(page, `reading-help-${vw}-${theme}-here`);
    await ctx.close();
  }
  console.log('\nd) Remove, from the page');
  {
    const ctx = await newContext({colorScheme: 'light'});
    const page = await ctx.newPage();
    watch(page, 'reading-help-remove');
    page.on('dialog', d => d.accept());
    await page.goto(`${B}/settings/reading-help/`);
    await page.evaluate(() => window.Parseh && Parseh.theme && Parseh.theme.set('light'));   // the theme is a pref: the dark run left it
    const row = page.locator('.it').filter({hasText: 'KaamelDict'});
    await row.waitFor({timeout: 10000});
    await row.getByRole('button', {name: /^Remove/}).first().click();
    await row.getByRole('button', {name: /^Remove$/}).click();
    await page.waitForFunction(() => {
      const r = [...document.querySelectorAll('.it')].find(r => /KaamelDict/.test(r.textContent));
      return r && /Get it/.test(r.textContent) && !/Installed/.test(r.textContent);
    }, null, {timeout: 20000});
    const row2 = page.locator('.it').filter({hasText: 'KaamelDict'});
    const after = (await row2.textContent()).replace(/\s+/g, ' ');
    console.log('  RAW the row after Remove: ' + after);
    assert(/Get it/.test(after) && !/Installed/.test(after), 'reading help: Remove took the list away and the row offers it again (Get it, not Installed)', after);
    await row2.scrollIntoViewIfNeeded();
    await shot(page, 'reading-help-1280-light-removed');
    const reader = await ctx.newPage();
    watch(reader, 'reader-after-remove');
    await reader.goto(`${B}/books/${B0.book.rel}/reader/`);
    await reader.waitForFunction(() => typeof DICT !== 'undefined' && DICT.ready && DICT.words);
    await reader.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
    await reader.locator(`.p1 [data-c="${B0.book.chunk}"]`).first().hover();
    await reader.waitForFunction(n => cloudC === n && !document.querySelector('#cloud').hidden, B0.book.chunk);
    await waitLooked(reader);
    const e = await reader.evaluate(READ, ['ادوارد', '#cloud']);
    console.log('  RAW ' + JSON.stringify(e));
    assert(e.found && !e.mark && !/edvārd/.test(e.text), 'reader after Remove: no list sound, no mark');
    await ctx.close();
  }
  assert(!errors.length, 'no page threw or had a request refused: ' + errors.join(' | '));
  assert(!/Traceback/.test(log.join('')), 'the hub printed no traceback');
  assert((await py(OWN)) === ownBefore, "the owner's files as they were");
} finally {
  if (browser) await browser.close().catch(() => {});
  if (hub) await hub.stop();
  await Deno.remove(bootDir, {recursive: true}).catch(() => {});
}
done();
