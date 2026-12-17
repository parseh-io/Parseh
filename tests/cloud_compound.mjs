// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome deno run --allow-all tests/cloud_compound.mjs
//      CLOUD_SHOTS=<dir> saves the pictures; CLOUD_DARK=1 draws the pages dark
// THE COMPOUND IN THE READERS' CLOUDS (a0.8.5, TODOs/PROMPT-a0.8.5-words-compound-gloss.md, part G): the look-up a
// book's and a video's cloud ask (serve.py _lookup_answer, lookup.in_context) gives each word the entries of several
// words standing around it in its sentence (`compounds`).  The cloud draws them FIRST, each once, then "each word
// alone", and a word's own hits do not say the compound again.  The English fixture book (its first chunk left
// unglossed) and the English fixture video are drawn, every request answered here: the dictionary by a stand-in
// whose answer carries "old man" around `old` and `man` -- on a computer (hover) and in a phone's form (a tap).
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('CLOUD_SHOTS') || '';
const DARK = !!Deno.env.get('CLOUD_DARK');
const TMP = await Deno.makeTempDir({prefix: 'parseh-cloud-compound-'});
const td = new TextDecoder();
let n = 0;
const check = (v, m) => { if (!v) throw Error('FAIL: ' + m); n++; console.log('  ok ' + m); };
const eq = (got, want, m) => check(JSON.stringify(got) === JSON.stringify(want),
  m + (JSON.stringify(got) === JSON.stringify(want) ? '' : '\n     got  ' + JSON.stringify(got) + '\n     want ' + JSON.stringify(want)));

const SETUP = String.raw`
import json, os, shutil, subprocess, sys
sys.path.insert(0, 'lib')
import languages
d = os.path.join(sys.argv[1], 'mini-en')
shutil.copytree('tests/fixtures/books/english/mini-en', d, ignore=shutil.ignore_patterns('reader', '.reader-key'))
ch = os.path.join(d, 'ch1.tex')
t = open(ch, encoding='utf-8').read()
old = r'\ch{}{The old man}{ðə oʊld mæn}{\dw{old}{oʊld} having lived a long time}{the old man}'
assert old in t
open(ch, 'w', encoding='utf-8').write(t.replace(old, r'\ch{}{The old man}{}{}{}'))
subprocess.run([sys.executable, 'lib/tex2html.py', '--book', d], check=True, capture_output=True)
print(json.dumps({'en': languages.LANGS['en'].as_json(), 'it': languages.gloss_or_default('en').as_json()}))
`;
const o = await new Deno.Command(PY, {args: ['-c', SETUP, TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!o.success) throw Error(td.decode(o.stderr));
const REG = JSON.parse(td.decode(o.stdout));

// the entry of two words, as lookup.around gives it, and the two words' own
const OLD_MAN = {entry: 90, headword: 'old man', pos: 'noun', senses: ['an elderly man', 'one\'s father (informal)']};
const CPD = {head: 'old man', pos: 'noun', hit: OLD_MAN, pieces: [[4, 3], [8, 3]], words: ['old', 'man']};
function answer(body) {
  if (body.about) return {ok: true, help: true, available: true, corpus_available: false, definitions: false,
                          source: {source: 'a test dictionary', licence: 'CC0'}};
  const words = [
    {word: 'old', hits: [{entry: 1, headword: 'old', pos: 'adj', senses: ['having lived a long time']}], tried: ['old'],
     compounds: [CPD]},
    // the word's own hits name the compound too, as look_up finds it from either word: said once, in its place
    {word: 'man', hits: [{entry: 2, headword: 'man', pos: 'noun', senses: ['an adult male']}, OLD_MAN], tried: ['man'],
     compounds: [CPD]},
  ];
  return {ok: true, words, pairs: [], pairs_more: false};
}
// what the cloud shows, in order: each block's heading and its entries' heads
const READ = () => {
  const d = document.querySelector('#cloud .ddict');
  if (!d) return null;
  return [...d.children].map(x => x.classList.contains('dw')
    ? (x.classList.contains('dcpd') ? 'compound ' : 'word ') + x.querySelector('.dwd').textContent.trim() + ': ' +
      [...x.querySelectorAll('.dhead2')].map(h => h.textContent.trim()).join(' | ')
    : x.classList.contains('dalone') ? 'label ' + x.textContent.trim() : null).filter(Boolean);
};
const WANT = ['compound old man: old man', 'label each word alone', 'word old: old', 'word man: man'];

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errors = [];
const MIME = {html: 'text/html', js: 'text/javascript', css: 'text/css', json: 'application/json'};
const FORMS = {computer: {viewport: {width: 1280, height: 900}},
               phone: {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, deviceScaleFactor: 2}};
try {
  for (const [form, opts] of Object.entries(FORMS)) {
    const touch = !!opts.hasTouch;
    // ======== the book reader ========
    {
      const ctx = await browser.newContext({...opts, colorScheme: DARK ? 'dark' : 'light'});
      const page = await ctx.newPage();
      page.on('pageerror', e => errors.push(form + ' book: ' + e.message));
      await page.route('**/*', async route => {
        const req = route.request(), url = new URL(req.url());
        if (url.hostname !== 'parseh.test') return route.abort();
        const path = decodeURIComponent(url.pathname);
        if (path.endsWith('/reader/__lookup')) return route.fulfill({json: answer(req.postDataJSON())});
        if (path === '/anki/decks') return route.fulfill({json: []});
        try {
          return route.fulfill({body: await Deno.readTextFile(path), contentType: MIME[path.split('.').pop()] || 'application/octet-stream'});
        } catch (_) { return route.fulfill({body: '{}', contentType: 'application/json'}); }
      });
      await page.goto(`http://parseh.test${TMP}/mini-en/reader/index.html`, {waitUntil: 'load'});
      await page.waitForFunction(() => DICT.ready);
      await page.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
      const w = page.locator('.p1 [data-c="0"]');
      if (touch) await w.tap(); else await w.hover();
      await page.waitForFunction(() => cloudC === 0 && !document.querySelector('#cloud').hidden &&
                                       document.querySelector('#cloud .ddict .dhead2'));
      eq(await page.evaluate(READ), WANT, `${form}, book: the compound first, once, then each word alone`);
      check(await page.evaluate(() => { const r = document.querySelector('#cloud').getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth + 0.5; }), `${form}, book: the cloud inside the screen`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/cloud-book-${form}${DARK ? '-dark' : ''}.png`});
      await ctx.close();
    }
    // ======== the player ========
    {
      const ctx = await browser.newContext({...opts, colorScheme: DARK ? 'dark' : 'light'});
      const page = await ctx.newPage();
      page.on('pageerror', e => errors.push(form + ' player: ' + e.message));
      const FIXV = 'tests/fixtures/videos/english/eN5wX7zA9bC';
      const ann = JSON.parse(await Deno.readTextFile(FIXV + '/annotations.json'));
      const cfg = {id: 'eN5wX7zA9bC', ann: '/fixture/en/annotations.json', lang: REG.en, gloss: REG.it,
                   local: true, notes: '', editable: {}};
      const html = (await Deno.readTextFile('youtube/lib/player.html')).replace('__YTFRANK__', JSON.stringify(cfg))
        .replaceAll('__BASE__', '/youtube').replaceAll('__LANG__', 'en').replaceAll('__LANG_DIR__', 'ltr');
      await page.route('**/*', async route => {
        const req = route.request(), url = new URL(req.url()), p = url.pathname;
        if (url.hostname !== 'parseh.test') return route.abort();
        const json = j => route.fulfill({json: j});
        if (p === '/blank') return route.fulfill({body: '<!doctype html><title>blank</title>', contentType: 'text/html'});
        if (p === '/video') return route.fulfill({body: html, contentType: 'text/html'});
        if (p === cfg.ann) return json(ann);
        if (p === cfg.ann.replace('annotations.json', 'video.json'))
          return route.fulfill({body: await Deno.readTextFile(FIXV + '/video.json'), contentType: 'application/json'});
        if (p.startsWith('/mt/')) return route.fulfill({status: 404, body: 'no model'});
        if (p === '/anki/decks') return json([]);
        if (p === '/lookup/api/decompositions') return json({ok: true, packs: []});
        if (p === '/youtube/api/lookup') return json(answer(req.postDataJSON()));
        try {
          const path = root + decodeURIComponent(p);
          return route.fulfill({body: await Deno.readTextFile(path), contentType: MIME[path.split('.').pop()] || 'application/octet-stream'});
        } catch (_) { return route.fulfill({body: '{}', contentType: 'application/json'}); }
      });
      await page.goto('http://parseh.test/blank');
      await page.evaluate(() => localStorage.clear());
      await page.goto('http://parseh.test/video');
      await page.waitForSelector('.seg .fa .w');
      await page.waitForFunction(() => !document.querySelector('#dictmode').hidden);
      await page.evaluate(() => document.querySelector('#dictmode').click());
      // caption 2's second phrase has nobody's vocabulary
      const w = page.locator('.seg[data-i="2"] .w[data-j="1"]');
      await w.scrollIntoViewIfNeeded();
      if (touch) await w.tap(); else await w.hover();
      await page.waitForFunction(() => !document.querySelector('#cloud').hidden &&
                                       document.querySelector('#cloud .ddict .dhead2'));
      eq(await page.evaluate(READ), WANT, `${form}, player: the compound first, once, then each word alone`);
      check(await page.evaluate(() => { const r = document.querySelector('#cloud').getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth + 0.5; }), `${form}, player: the cloud inside the screen`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/cloud-player-${form}${DARK ? '-dark' : ''}.png`});
      await ctx.close();
    }
  }
  eq(errors, [], 'no page error');
} finally {
  await browser.close();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`cloud_compound: ${n} passed`);
