// SPDX-License-Identifier: GPL-3.0-or-later
// "WHAT THE OTHER LOOKUP FINDS" IN A BOOK BUILT BEFORE IT, WITHOUT A REBUILD (lib/lookupboth.js, loaded from Parseh at
// view time; the coordinator's order of 12-26, as tests/dictlink_old_reader.mjs for the link).  The fixture book's
// reader is built by a0.8.6's own tex2html (git archive of the tag), then served by this tree; a word of its dictionary
// panel, on a computer at 1280 and in the phone's sheet at 390, light and dark, must have the control once, and pressed
// it must say what the other lookup finds.  A reader built by this tree has it exactly once too (its own dictFill's).
//     CHROME_BIN=… PARSEH_PYTHON=… CLOUD_DATA=<dir with dict/> deno run --allow-all tests/lookup_both_old_reader.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const DATA = Deno.env.get('CLOUD_DATA') || '/home/bruno/.cache/parseh-a087-core';
const SHOTS = Deno.env.get('SHOTS') || '';
const OLD_TAG = Deno.env.get('OLD_TAG') || 'a0.8.6';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
try { Deno.statSync(DATA + '/dict'); } catch (_e) {
  console.log(`skipped: no dictionaries at ${DATA}/dict`); console.log('COUNTS ' + JSON.stringify({passed: 0, failed: 0, skipped: 1})); Deno.exit(77);
}
const run = async (cmd, args, opt = {}) => {
  const o = await new Deno.Command(cmd, {args, stdout: 'piped', stderr: 'piped', ...opt}).output();
  if (!o.success) throw Error(`${cmd} ${args.join(' ').slice(0, 80)}: ${td.decode(o.stderr)}`);
  return td.decode(o.stdout);
};
const TMP = await Deno.makeTempDir({prefix: 'parseh-lookupboth-old-'});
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
const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP + '/tree', String(port), '--data', DATA, '--dict-only'],
                                  stdout: 'null', stderr: 'null'}).spawn();
const B = `http://127.0.0.1:${port}`;
for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
async function theme(p, t) {
  await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
    if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
  await p.waitForFunction(x => document.documentElement.getAttribute('data-theme') === x, t, {timeout: 8000}).catch(() => {});
  const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
  const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
  return d[0] === t && (lum < 100) === (t === 'dark');
}
try {
  for (const which of ['old', 'new']) {
    await build(which);
    const page0 = await Deno.readTextFile(MADE.book_dir + '/reader/index.html');
    if (which === 'old') ok(!page0.includes('ParsehLookupBoth'), `the reader built by ${OLD_TAG} has no call to the control of its own`);
    for (const [w, h] of [[1280, 900], [390, 844]]) for (const t of ['light', 'dark']) {
      const phone = w < 600, tag = `${which === 'old' ? OLD_TAG : 'this tree'}'s reader ${w} ${t}`;
      const ctx = await br.newContext(phone ? {viewport: {width: w, height: h}, isMobile: true, hasTouch: true, colorScheme: t}
                                            : {viewport: {width: w, height: h}, colorScheme: t});
      await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => (away.push(r.request().url()), r.abort()));
      const p = await ctx.newPage();
      p.on('pageerror', e => errs.push(`${tag}: ${e.message}`));
      await p.goto(`${B}${MADE.book}/reader/`);
      ok(await theme(p, t), `${tag}: drawn ${t}`);
      await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready && DICT.words, null, {timeout: 30000}).catch(() => {});
      await p.evaluate(() => { try { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); } catch (_e) {} });
      const n = await p.evaluate(() => { for (let n = 0; n < SRC.length; n++) if ((SRC[n] || [])[1] && document.querySelector(`.p1 [data-c="${n}"]`)) return n; return -1; });
      const x = p.locator(`.p1 [data-c="${n}"]`).first();
      await x.scrollIntoViewIfNeeded();
      if (phone) await x.tap(); else await x.hover();
      await p.waitForSelector('#cloud .ddict .dw, .m-dsheet .ddict .dw', {timeout: 30000}).catch(() => {});
      await sleep(1200);
      const asks = await p.evaluate(() => [...document.querySelectorAll('#cloud .ddict .lkb-ask, .m-dsheet .ddict .lkb-ask')]
        .filter(e => e.getClientRects().length).length);
      ok(asks === 1, `${tag}: "What the other lookup finds" once under the panel's answer (${asks})`);
      if (asks) {
        const b = p.locator('#cloud .ddict .lkb-ask, .m-dsheet .ddict .lkb-ask').first();
        await b.scrollIntoViewIfNeeded();
        await b.click();
        const said = await p.locator('#cloud .ddict .lkb-same, #cloud .ddict .lkb-head, .m-dsheet .ddict .lkb-same, .m-dsheet .ddict .lkb-head')
          .first().innerText({timeout: 60000}).catch(() => '');
        ok(/^The new lookup finds( the same\.|:)$/.test(said), `${tag}: pressed, it says what the new lookup finds: ${said}`);
        if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await p.screenshot({path: `${SHOTS}/old-reader-${which}-${w}-${t}-asked.png`}); }
      }
      await ctx.close();
    }
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off the computer', away.join(' | '));
} finally {
  await br.close();
  try { hub.kill('SIGTERM'); } catch (_e) {}
  await hub.status;
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\nlookup_both_old_reader: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
