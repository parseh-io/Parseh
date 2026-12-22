// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/own_dict_pages.mjs
//      OWN_DICT_DIR=<dir>  the three built dictionaries in their own language to show (fa, tr, it .own.wiktionary.db);
//                          without it, small ones are built here from tests/test_owndict.py's pages (nothing fetched)
//      OWN_FETCH=1         press Get it on the Persian row: the pinned dump of the Persian Wiktionary is fetched from
//                          Wikimedia (19 MB), checked and built, through the page
//      OWN_SHOTS=<dir>     saves the pictures
//
// THE DICTIONARY IN ITS OWN LANGUAGE ON THE READING HELP PAGE (a0.8.7, the local-glossing brief B). Driven on the REAL
// hub, serve.main() over a temporary tree (every store in there). Every action is the page's own.
//  a) Persian, Turkish and Italian each have a row: what it is, whose (its credit, CC BY-SA 4.0), how much it holds,
//     an example in words; 1280 light and dark, 390
//  b) Remove from the page: the row offers it again, with the pinned download's size
//  c) (OWN_FETCH) Get it from the page: fetched, checked, built, Installed, with its counts
//  d) no page threw or had a request refused; the hub printed no traceback
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'parseh-own-'});
const SHOTS = Deno.env.get('OWN_SHOTS') || '';
const FROM = Deno.env.get('OWN_DICT_DIR') || '';
const FETCH = Deno.env.get('OWN_FETCH') === '1';
const td = new TextDecoder();
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
async function py(code, ...args) {
  const o = await new Deno.Command(PY, {args: ['-c', code, ...args], cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  if (o.code) throw Error(td.decode(o.stderr) || td.decode(o.stdout));
  return td.decode(o.stdout);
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

const BUILD = String.raw`
import gzip, json, os, shutil, sys
from pathlib import Path
sys.path[:0] = ['lib', 'tests']
tmp, src = Path(sys.argv[1]), sys.argv[2]
root = tmp / 'root'
for d in (root / 'youtube' / 'videos', tmp / 'library', tmp / 'exercises', tmp / 'anki', tmp / 'tray', tmp / 'config',
          tmp / 'dict', tmp / 'nocorpus', tmp / 'nomt'):
    d.mkdir(parents=True, exist_ok=True)
os.symlink(os.path.abspath('lib'), str(root / 'lib'))
os.symlink(os.path.abspath('youtube/lib'), str(root / 'youtube' / 'lib'))
import lookup, owndict
lookup.DICT_DIR = str(tmp / 'dict')
if src:
    for c in ('fa', 'tr', 'it'):
        shutil.copy(os.path.join(src, '%s.own.wiktionary.db' % c), lookup.DICT_DIR)
else:
    import test_owndict as T
    p = tmp / 'fa.xml.bz2'; p.write_bytes(T.dump(T.PAGES))
    owndict.build('fa.wiktionary', src=str(p), say=lambda *a: None)
    p = tmp / 'tr.jsonl.gz'; p.write_bytes(gzip.compress('\n'.join(json.dumps(o, ensure_ascii=False) for o in T.KAIKKI).encode()))
    owndict.build('tr.wiktionary', src=str(p), say=lambda *a: None)
print(json.dumps({k: owndict.about(k + '.wiktionary').get('entries') for k in ('fa', 'tr', 'it')}))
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
corpus.CORPUS_DIR = str(tmp / 'nocorpus')
getmt.MT_DIR = str(tmp / 'nomt')
getmt.ENGINE_DIR = str(tmp / 'nomt' / 'engine')
# UNTIL lib/settingspage.py (lane models') names the two routes, the harness does, as the release will
import settingspage
settingspage.ROUTES.setdefault('/lookup/api/getown', ('reading.get',))
settingspage.ROUTES.setdefault('/lookup/api/dropown', ('reading.remove',))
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
serve.main()
`;

const errors = [];
let hub = null, browser = null;
const log = [];
try {
  const counts = JSON.parse((await py(BUILD, TMP, FROM)).trim().split('\n').pop());
  console.log('  RAW built here: ' + JSON.stringify(counts));
  const port = freePort();
  hub = new Deno.Command(PY, {args: ['-c', SERVE, TMP, String(port)], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
  drain(hub.stdout, log); drain(hub.stderr, log);
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 200; i++) {
    try { const r = await fetch(B + '/settings/reading-help/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    await new Promise(r => setTimeout(r, 150));
  }
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const newContext = async (opts = {}) => {
    const ctx = await browser.newContext(Object.assign({viewport: {width: 1280, height: 900}, serviceWorkers: 'block'}, opts));
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => route.abort());
    return ctx;
  };
  function watch(page, name) {
    page.on('pageerror', e => errors.push(name + ' pageerror: ' + e.message));
    page.on('response', r => {
      const u = new URL(r.url());
      if (u.host === `127.0.0.1:${port}` && r.status() >= 400) errors.push(name + ' ' + r.status() + ' ' + u.pathname);
    });
  }
  const shot = async (page, name) => { if (SHOTS) await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: false}); };
  const open = async (page, code) => {
    await page.waitForSelector('[data-lang-card], [data-open]');
    const b = page.locator(`[data-open="${code}"]`);
    if (await b.count()) await b.first().click();
    await page.waitForSelector(`[data-lang-card="${code}"]`);
  };
  const ROWS = [['fa', 'Persian Wiktionary', /Persian words explained in Persian/, /دست/],
                ['tr', 'Turkish Wiktionary', /Turkish words explained in Turkish/, /göz/],
                ['it', 'Italian Wiktionary', /Italian words explained in Italian/, /mano/]];

  /* ---------------- a) the rows ---------------- */
  for (const [vw, theme] of [[1280, 'light'], [1280, 'dark'], [390, 'light']]) {
    console.log(`\na) Reading help, ${vw} px, ${theme}`);
    const ctx = await newContext({viewport: {width: vw, height: 900}, colorScheme: theme});
    const page = await ctx.newPage();
    watch(page, `reading-help-${vw}-${theme}`);
    await page.goto(`${B}/settings/reading-help/`);
    await page.evaluate(t => window.Parseh && Parseh.theme && Parseh.theme.set(t), theme);
    for (const [code, name, what, eg] of ROWS) {
      const have = counts[code] != null;
      if (vw !== 1280 && code !== 'fa') continue;
      if (!have && !FROM) continue;
      await open(page, code);
      const row = page.locator(`[data-lang-card="${code}"] .it`).filter({hasText: name});
      await row.waitFor({timeout: 10000});
      await row.scrollIntoViewIfNeeded();
      const t = (await row.textContent()).replace(/\s+/g, ' ');
      console.log('  RAW the row: ' + t);
      assert(what.test(t) && t.includes(name), `${code} ${vw} ${theme}: the row names the source and what it is`);
      assert(eg.test(t) && !/</.test(t), `${code} ${vw} ${theme}: its example in words`);
      assert(/CC BY-SA 4\.0/.test(t) && /Wiktionary contributors/.test(t), `${code} ${vw} ${theme}: its credit`);
      assert(/Installed/.test(t) && /entries/.test(t) && /senses/.test(t), `${code} ${vw} ${theme}: here, with what it holds`);
      const box = await row.boundingBox();
      assert(box && box.x >= -0.5 && box.x + box.width <= vw + 0.5, `${code} ${vw} ${theme}: inside the screen`);
      await shot(page, `own-${code}-${vw}-${theme}`);
    }
    await ctx.close();
  }

  /* ---------------- b) Remove, from the page ---------------- */
  console.log('\nb) Remove the Persian one, from the page');
  {
    const ctx = await newContext({colorScheme: 'light'});
    const page = await ctx.newPage();
    watch(page, 'remove');
    page.on('dialog', d => d.accept());
    await page.goto(`${B}/settings/reading-help/`);
    await page.evaluate(() => window.Parseh && Parseh.theme && Parseh.theme.set('light'));
    await open(page, 'fa');
    const row = () => page.locator('[data-lang-card="fa"] .it').filter({hasText: 'Persian Wiktionary'});
    await row().waitFor({timeout: 10000});
    await row().getByRole('button', {name: /^Remove/}).first().click();
    const confirm = row().getByRole('button', {name: /^Remove$/});
    if (await confirm.count()) await confirm.click();
    await page.waitForFunction(() => {
      const r = [...document.querySelectorAll('[data-lang-card="fa"] .it')].find(r => /Persian Wiktionary/.test(r.textContent));
      return r && /Get it/.test(r.textContent) && !/Installed/.test(r.textContent);
    }, null, {timeout: 20000});
    const t = (await row().textContent()).replace(/\s+/g, ' ');
    console.log('  RAW the row after Remove: ' + t);
    assert(/19 MB/.test(t), 'after Remove: the row offers it again with the pinned download\'s size');
    assert(!(await py("import sys,os; print(os.path.exists(sys.argv[1]))", `${TMP}/dict/fa.own.wiktionary.db`)).includes('True'),
           'after Remove: the file is gone from dict/');
    await row().scrollIntoViewIfNeeded();
    await shot(page, 'own-fa-1280-light-removed');

    /* ---------------- c) Get it, from the page ---------------- */
    if (FETCH) {
      console.log('\nc) Get it, from the page: the pinned dump fetched from Wikimedia, checked and built');
      await row().getByRole('button', {name: /^Get it/}).first().click();
      const go = row().getByRole('button', {name: /^(Get it|Download|Yes)/});
      await page.waitForTimeout(800);
      if (/Get it|Download/.test((await row().textContent()) || '') && await go.count() && !(await row().textContent()).match(/MB of/))
        await go.first().click().catch(() => {});
      await page.waitForFunction(() => {
        const r = [...document.querySelectorAll('[data-lang-card="fa"] .it')].find(r => /Persian Wiktionary/.test(r.textContent));
        return r && /Installed/.test(r.textContent);
      }, null, {timeout: 300000, polling: 1000});
      const t2 = (await row().textContent()).replace(/\s+/g, ' ');
      console.log('  RAW the row after Get it: ' + t2);
      assert(/Installed/.test(t2) && /[0-9][0-9 ,.]* entries/.test(t2), 'Get it: fetched, checked, built, Installed, with its counts');
      await row().scrollIntoViewIfNeeded();
      await shot(page, 'own-fa-1280-light-got');
    }
    await ctx.close();
  }
  assert(!errors.length, 'no page threw or had a request refused: ' + errors.join(' | '));
  assert(!/Traceback/.test(log.join('')), 'the hub printed no traceback');
  console.log(`\n${passed} passed`);
} finally {
  if (browser) await browser.close().catch(() => {});
  if (hub) { try { hub.kill('SIGTERM'); } catch (_) {} await hub.status.catch(() => {}); }
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
