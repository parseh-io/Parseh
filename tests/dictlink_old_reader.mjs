// SPDX-License-Identifier: GPL-3.0-or-later
// Needs: dict:fa
// "OPEN IN THE DICTIONARY" IN A BOOK BUILT BEFORE a0.8.7, WITHOUT A REBUILD (lib/dictlink.js, loaded from Parseh at view
// time).  The fixture book's reader is built by a0.8.6's own tex2html (git archive of the tag a0.8.6: lib/ and
// markdown/), then served by this tree; a word of its dictionary panel, on a computer at 1280 and in the phone's sheet at
// 390, light and dark, must have the link, its address naming the word as the row heads it (q), the sentence the chunk
// stands in (s) and where the word is found there (at).  And a reader built by this tree has exactly one link a row (its
// own dictFill's; the loaded file adds none).
//     CHROME_BIN=… PARSEH_PYTHON=… [CLOUD_DATA=<dir with dict/>] deno run --allow-all tests/dictlink_old_reader.mjs
//     (the dictionaries: CLOUD_DATA's, else the checkout's own dict/ -- the full set-up's)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, helper, onPage, still, skip, until, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const isFile = f => { try { return Deno.statSync(f).isFile; } catch (_e) { return false; } };
const DATA = Deno.env.get('CLOUD_DATA') || (isFile(ROOT + '/dict/fa.db') ? ROOT : '');
const SHOTS = Deno.env.get('SHOTS') || '';
const OLD_TAG = Deno.env.get('OLD_TAG') || 'a0.8.6';
// a soft check, as the suite's own ok() was: a failure is said with what was seen and the suite goes on
const ok = (c, m, d) => check(c, m, c || !d ? undefined : d);
if (!DATA) skip('no Persian dictionary here (dict/fa.db, the full set-up\'s), and CLOUD_DATA unset');
const run = async (cmd, args) => (await helper(`${cmd} ${args.join(' ').slice(0, 60)}`, cmd, args)).out;
const TMP = await Deno.makeTempDir({prefix: 'parseh-dictlink-old-'});
// a0.8.6's builder, from the tag
const OLD = TMP + '/old';
await Deno.mkdir(OLD);
await run('bash', ['-c', `git archive ${OLD_TAG} lib markdown | tar -x -C "${OLD}"`]);
const MADE = JSON.parse((await run(PY, ['tests/glossjob_harness.py', 'build', TMP + '/tree'])).trim().split('\n').pop());
// every gloss blanked (a word's panel is the dictionary's), the reader built again: by a0.8.6 (old) or this tree (new)
const build = which => run(PY, ['-c', String.raw`
import os, subprocess, sys
sys.path[:0] = ['tests', 'lib', 'markdown/exlex']
import texwrite as X
from pathlib import Path
b = Path(sys.argv[1]); p = str(b / 'ch1.tex'); repo = sys.argv[2]
for k, r in enumerate(X.read_chunks(p)):
    if r['macro'] != 'chp':
        X.edit_chunk(p, k, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
r = subprocess.run([sys.executable, 'lib/tex2html.py', '--book', str(b)], capture_output=True, text=True, cwd=repo)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
climb = os.path.relpath(repo, str(b / 'reader')).replace(os.sep, '/') + '/'
for page in (b / 'reader').glob('*.html'):
    page.write_text(page.read_text(encoding='utf-8').replace(climb, '/'), encoding='utf-8')
`, MADE.book_dir, which === 'old' ? OLD : ROOT]);
const hub = await startServer({harness: 'tests/glossjob_harness.py', args: ['serve', TMP + '/tree', '{port}', '--data', DATA, '--dict-only'],
                               ready: '/', stdout: 'null'});
const B = hub.base;
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
async function theme(p, t) {
  await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
    if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
  // a timeout here is the check's red: the caller's check says it, with the theme the page wore
  const late = await onPage(p, x => document.documentElement.getAttribute('data-theme') === x, t, `the page wearing ${t}`,
                            {ms: 8000}).then(() => '', e => e.message);
  const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
  const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
  return [d[0] === t && (lum < 100) === (t === 'dark'), late || d.join(', ')];
}
try {
  for (const which of ['old', 'new']) {
    await build(which);
    const page0 = await Deno.readTextFile(MADE.book_dir + '/reader/index.html');
    if (which === 'old') ok(!page0.includes('ParsehDictLink'), `the reader built by ${OLD_TAG} has no call to the link of its own`);
    for (const [w, h] of [[1280, 900], [390, 844]]) for (const t of ['light', 'dark']) {
      const phone = w < 600, tag = `${which === 'old' ? OLD_TAG : 'this tree'}'s reader ${w} ${t}`;
      const ctx = await br.newContext(phone ? {viewport: {width: w, height: h}, isMobile: true, hasTouch: true, colorScheme: t}
                                            : {viewport: {width: w, height: h}, colorScheme: t});
      await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => (away.push(r.request().url()), r.abort()));
      const p = await ctx.newPage();
      p.on('pageerror', e => errs.push(`${tag}: ${e.message}`));
      await p.goto(`${B}${MADE.book}/reader/`);
      const [worn, seen] = await theme(p, t);
      ok(worn, `${tag}: drawn ${t}`, seen);
      // the dictionary loaded: a timeout is the row checks' red, said with them
      const unread = await onPage(p, () => !!(typeof DICT === 'object' && DICT.ready && DICT.words), null, `${tag}: the dictionary loaded`,
                                  {ms: 30000}).then(() => '', e => e.message);
      await p.evaluate(() => { try { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); } catch (_e) {} });
      const n = await p.evaluate(() => { for (let n = 0; n < SRC.length; n++) if ((SRC[n] || [])[1] && document.querySelector(`.p1 [data-c="${n}"]`)) return n; return -1; });
      const x = p.locator(`.p1 [data-c="${n}"]`).first();
      await x.scrollIntoViewIfNeeded();
      if (phone) await x.tap(); else await x.hover();
      // the panel's rows drawn and standing still (the old 1.2 s after the first row: the panel fills a row at a time,
      // and the link's file adds its links after); a timeout is the row checks' red, said with them
      const readRows = () => p.evaluate(() => [...document.querySelectorAll('#cloud .ddict > .dw:not(.dcpd), .m-dsheet .ddict > .dw:not(.dcpd)')]
        .filter(r => r.getClientRects().length).map(r => {
          const a = r.querySelectorAll('.pz-dictlink'), h = r.querySelector('.dwd');
          return {links: a.length, href: a[0] ? a[0].getAttribute('href') : '', head: h && h.firstChild ? h.firstChild.textContent.trim() : ''};
        }));
      let why = unread;
      const rows = await until(async () => (await readRows()).length, `${tag}: the panel's first word row`, {ms: 30000})
        .then(() => still(readRows, `${tag}: the panel's word rows standing still`, {quiet: 600, ms: 15000}))
        .catch(async e => { why = [why, e.message].filter(Boolean).join('; '); return await readRows(); });
      const sentence = await p.evaluate(n => chunkCtx(n).sentence, n);
      ok(rows.length > 0, `${tag}: the panel's word rows (${rows.length})`, why);
      ok(rows.length && rows.every(r => r.links === 1), `${tag}: each has one "Open in the Dictionary"`, JSON.stringify(rows.map(r => r.links)));
      const r0 = rows.find(r => r.href);
      if (r0) {
        const u = new URL(r0.href, B), q = u.searchParams.get('q'), s = u.searchParams.get('s'), at = +u.searchParams.get('at');
        ok(u.pathname === '/dictionary/fa/' && q === r0.head.replace(/^[\p{P}\s]+|[\p{P}\s]+$/gu, ''),
           `${tag}: its address names the word as the row heads it (${r0.head} → ${q})`);
        ok(s === sentence && at >= 0 && s.slice(at).startsWith(q), `${tag}: the sentence its chunk stands in, and where the word is there (at ${at})`);
      }
      if (SHOTS && which === 'old') { await Deno.mkdir(SHOTS, {recursive: true}); await p.screenshot({path: `${SHOTS}/dictlink-old-${w}-${t}.png`}); console.log(`  shot ${SHOTS}/dictlink-old-${w}-${t}.png`); }
      await ctx.close();
    }
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off the computer', away.join(' | '));
} finally {
  await br.close();
  await hub.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();
