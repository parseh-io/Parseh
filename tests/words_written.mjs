// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WRITTEN DATABASE ON THE WORDS PAGES (a0.8.7, lane written-words; docs/written-database.md), DRIVEN on the REAL
   hub over a Persian pack THE REAL BUILDER made with both written rules on (tests/words_written_harness.py), on the
   computer at 1280 and in the app's frame (a device, tests/lib/applaunch.mjs) at 390, light and dark, with contrast:

     a) a UNIT THE WRITTEN ENTRIES BROUGHT (قطعا "certainly"), its word's page: "Not in the dictionary: this word comes
        from the written entries (an AI model's, checked by another)", its meaning "a written entry (AI model) names
        it", the written block under its own heading "not a published dictionary";
     b) a WRITTEN MEANING of a dictionary's word (کار "job"): said apart from the dictionary's lines, credited;
     c) THE PACK KNOWS ITS WRITTEN FILE (the computer): the pair's page says nothing while the file is the one the pack
        was built with; the file changed, it says "the entries written by an AI model changed after the pack was
        built" beside the page's own build button;
     e) A DECK OF OLDER RULES (6): the Italian deck, no written file, says nothing of them; the Persian deck does;
     d) every line of a) and b) reads: 4.5 : 1 or more against what is behind it; no page error.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/words_written.mjs      SHOTS=<dir>  THEMES=light,dark */
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, eq, until, failed, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
import { startDevice } from './lib/applaunch.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('SHOTS') || '';
const THEMES = (Deno.env.get('THEMES') || 'light,dark').split(',');
const TMP = await Deno.makeTempDir({prefix: 'parseh-wwritten-'});
const td = new TextDecoder();
async function run(args) {
  const o = await new Deno.Command(PY, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  if (o.code) throw Error(td.decode(o.stderr) + td.decode(o.stdout));
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const own = async () => td.decode((await new Deno.Command(PY, {args: ['-c', OWN], cwd: root, stdout: 'piped'}).output()).stdout);
const configBefore = await own();
const errors = [];
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
}
// each text run of the selector's elements against the first opaque background behind it
const contrast = sel => {
  const rgb = s => { const m = (s || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const v = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1}; };
  const lum = c => { const f = x => { x /= 255; return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const bg = e => { for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor);
    if (c && c.a >= 0.99) return c; } return {r: 255, g: 255, b: 255}; };
  const out = [];
  for (const F of document.querySelectorAll(sel)) for (const e of [F, ...F.querySelectorAll('*')]) {
    if (!e.getClientRects().length || ![...e.childNodes].some(t => t.nodeType === 3 && t.textContent.trim())) continue;
    const a = lum(rgb(getComputedStyle(e).color)), b = lum(bg(e));
    out.push({t: e.textContent.trim().slice(0, 40), r: Math.round((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) * 100) / 100});
  }
  return out;
};
const KEY = 'قطعا', KAR = 'کار';
const SAYS = ['[data-wd-dicts-word-written]', '[data-wd-dicts-notin]', '[data-wd-written]'];

async function pages(page, at, base) {
  // a) the unit the written entries brought
  await page.goto(`${base}/words/fa-en/word/${encodeURIComponent(KEY)}`);
  await page.waitForSelector('[data-wd-dicts]');
  const word = (await page.locator('[data-wd-dicts-word-written]').textContent()).replace(/\s+/g, ' ');
  eq(word, 'Not in the dictionary: this word comes from the written entries (an AI model’s, checked by another).',
     `${at}: ${KEY}'s page says the word comes from the written entries`);
  const notin = (await page.locator('[data-wd-dicts-notin]').allTextContents()).map(x => x.replace(/\s+/g, ' '));
  assert(notin.some(x => /“certainly”.*a written entry \(AI model\) names it/.test(x)), `${at}: its meaning credited (${JSON.stringify(notin)})`);
  eq((await page.locator('[data-wd-written-head]').textContent()).replace(/\s+/g, ' ').trim(),
     'Written entries (AI model) — not a published dictionary', `${at}: the written block under its own heading`);
  assert(await page.locator('[data-wd-written]').isVisible(), `${at}: the written block shown`);
  let low = (await page.evaluate(contrast, SAYS.join(','))).filter(x => x.r < 4.5);
  eq(low, [], `${at}: ${KEY}'s lines read (4.5 : 1 or more)`);
  if (SHOTS) await page.locator('[data-wd-dicts]').screenshot({path: `${SHOTS}/written-unit-${at.replace(/ /g, '-')}.png`});
  // b) a written meaning of a dictionary's word
  await page.goto(`${base}/words/fa-en/word/${encodeURIComponent(KAR)}`);
  await page.waitForSelector('[data-wd-dicts]');
  eq(await page.locator('[data-wd-dicts-word-written]').count(), 0, `${at}: ${KAR}, a dictionary's word, is not said to come from them`);
  const kn = (await page.locator('[data-wd-dicts-notin]').allTextContents()).map(x => x.replace(/\s+/g, ' '));
  assert(kn.some(x => /“job”.*a written entry \(AI model\) names it/.test(x)), `${at}: ${KAR}'s "job" credited (${JSON.stringify(kn)})`);
  assert((await page.locator('[data-wd-dent]').count()) >= 1, `${at}: its dictionary entry shown`);
  low = (await page.evaluate(contrast, SAYS.join(','))).filter(x => x.r < 4.5);
  eq(low, [], `${at}: ${KAR}'s lines read (4.5 : 1 or more)`);
  if (SHOTS) await page.locator('[data-wd-dicts]').screenshot({path: `${SHOTS}/written-meaning-${at.replace(/ /g, '-')}.png`});
}

let srv = null, browser = null, dev = null;
try {
  if (SHOTS) await Deno.mkdir(SHOTS, {recursive: true});
  await run(['tests/words_written_harness.py', 'build', TMP]);
  srv = await startServer({harness: 'tests/words_written_harness.py', args: ['serve', TMP, '{port}'], ready: '/__activity', ms: 90000});
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  for (const theme of THEMES) {
    const at = `computer 1280 ${theme}`;
    console.log(`\n== ${at}`);
    const ctx = await browser.newContext({viewport: {width: 1280, height: 800}, colorScheme: theme});
    await ctx.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, theme);
    // the theme is the server's too (lib/prefs.js): what the pass before left there would win over localStorage
    const kept = await fetch(srv.base + '/__prefs', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({by: 'words_written', settings: {parseh_theme: {v: theme, at: Math.floor(Date.now() / 1000) + 5}}})});
    assert(kept.ok, `${at}: the theme kept on the server`);
    await kept.body?.cancel();
    const page = await ctx.newPage();
    watch(page, at);
    await pages(page, at, srv.base);
    eq(await page.evaluate(() => document.documentElement.dataset.theme || document.documentElement.getAttribute('data-theme')), theme, `${at}: drawn ${theme}`);
    await ctx.close();
  }
  // c) the pack knows its written file: the pair's page, the computer
  {
    const page = await browser.newPage({viewport: {width: 1280, height: 800}});
    watch(page, 'pair page');
    await page.goto(`${srv.base}/words/fa-en/`);
    await until(() => page.locator('[data-pack-state], [data-wd-pack]').count(), 'the pack line', {ms: 10000});
    eq(await page.locator('[data-pack-state="behind"]').count(), 0, 'the file the pack was built with: nothing said');
    const f = `${TMP}/written/fa-en.written.tsv`;
    await Deno.writeTextFile(f, (await Deno.readTextFile(f)) + 'شهر\tword\tشهر\tNOUN\t\ttown\t\t\t{}\t\ttown\t\t\t\n');
    await page.reload();
    await page.waitForSelector('[data-pack-state="behind"]', {timeout: 10000});
    const why = (await page.locator('[data-pack-state="behind"]').textContent()).replace(/\s+/g, ' ');
    assert(why.includes("the written entries (an AI model's) were enlarged or changed after the pack was built"), `the file changed: said (${why})`);
    assert(/build it again/.test(why), 'with the page\'s own words for a pack that can be built again');
    const button = page.locator('button', {hasText: /^Build the practice pack again|^Build it again|^Build again/});
    assert(await button.count() >= 1 && await button.first().isVisible(), 'its build button there');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/written-behind-computer.png`});
    // e) A DECK OF OLDER RULES (rules 6, as a0.8.6 built it): behind for the written rules only where a rebuild would
    //    change it.  The Italian deck (no written file for its pair) says nothing of them; the Persian deck does
    await page.goto(`${srv.base}/words/it-en/`);
    await until(() => page.locator('[data-pack-state], [data-wd-pack]').count(), 'the Italian pack line', {ms: 10000});
    const it = (await page.locator('[data-pack-state="behind"]').allTextContents()).join(' ');
    console.log('  raw, the Italian deck of rules 6: ' + JSON.stringify(it));
    assert(!/written entries/.test(it), 'the Italian deck of rules 6 says nothing of the written entries');
    await Deno.writeTextFile(f, (await Deno.readTextFile(f)).split('\n').filter(l => !l.startsWith('شهر\t')).join('\n'));
    await run(['tests/words_written_harness.py', 'rules', `${TMP}/corpus/fa-en.words.db`, '6']);
    await page.goto(`${srv.base}/words/fa-en/`);
    await page.waitForSelector('[data-pack-state="behind"]', {timeout: 10000});
    const fa = (await page.locator('[data-pack-state="behind"]').textContent()).replace(/\s+/g, ' ');
    console.log('  raw, the Persian deck of rules 6: ' + JSON.stringify(fa));
    assert(fa.includes('before Parseh read the written entries (an AI model\'s, checked) for meanings and words its sentences may earn'),
           'the Persian deck of rules 6 is behind for them, the written rules being on');
    if (SHOTS) await page.screenshot({path: `${SHOTS}/written-rules6-persian.png`});
    await page.close();
  }
  // the app's frame at 390: a device holding the same pack
  dev = await startDevice({tree: 'empty', partner: false, form: 'phone'});
  watch(dev.page, 'app');
  await Deno.mkdir(dev.tree + '/corpus', {recursive: true});
  await run(['tests/words_written_harness.py', 'pack', dev.tree + '/corpus/fa-en.words.db']);
  for (const theme of THEMES) {
    const at = `app 390 ${theme}`;
    console.log(`\n== ${at}`);
    await dev.open('/words/fa-en/');
    await dev.page.evaluate(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, theme);
    const w = await dev.page.evaluate(() => innerWidth);
    eq(w, 390, `${at}: the frame is 390 wide`);
    await pages(dev.page, at, new URL(dev.page.url()).origin);
    eq(await dev.page.evaluate(() => [document.documentElement.getAttribute('data-app'), document.documentElement.dataset.theme]),
       ['android', theme], `${at}: the app mode, ${theme}`);
  }
  eq(errors, [], 'no page error');
  eq(await own(), configBefore, "the checkout's config/ as it was");
} catch (e) {
  failed(String(e.stack || e));
  if (errors.length) console.error('page errors: ' + JSON.stringify(errors));
}
if (dev) await dev.close();
if (browser) await browser.close();
if (srv) await srv.stop();
try { await Deno.remove(TMP, {recursive: true}); } catch (_) {}
done();
