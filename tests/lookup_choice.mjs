// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/lookup_choice.mjs
//
// THE DICTIONARY LOOKUP IS A PERSON'S CHOICE, PER LANGUAGE (a0.8.7, the owner's ruling of 12-25;
// docs/lookup-by-language.md). Driven on the REAL server (tests/dictdoor_harness.py serve: every store of config/ in
// a temporary tree), with the door's small Persian and Italian dictionaries (dictdoor_harness.py fixture), no analyzer
// asked. Every change is the page's own.
//  a) Settings -> Reading help: each language with dictionaries of its own has "Dictionary lookup for <language>",
//     on its row's default (Persian "the established one"; Italian "the new one", on by default from a0.8.7 by its
//     four-way read of 12-25, tools/lookup/state/it.record.json); English (none of its own) has no such line
//  b) choosing "the new one" for Persian saves dict_lookup:fa = new through /__prefs, in the tree's prefs.json
//  c) the Dictionary door follows it: Persian کتاب‌ها is answered by the new lookup (via "analyzer" where analysis/ is
//     installed, else "peel"), where the established
//     one answered through the door's own ending route (via "lemma"); Italian l'casa, beside it, is still answered as
//     before, by the new lookup, its default (via "peel") (another device's Settings, served only in the app's own mode, is held by
//     tests/test_resolve.py TheLookupIsChosenPerLanguage: lib/appsettings.py levels() says the same per language)
//  d) choosing "the established one" again gives back the established answer
//  e) no page threw; the server printed no traceback
// In this small fixture the door's own steps reach every form either way, so what changes is WHO answers (`via`),
// not whether a form is found.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'parseh-lookup-choice-'});
const td = new TextDecoder();
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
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
const errors = [], log = [];
let hub = null, browser = null;
try {
  const fix = await new Deno.Command(PY, {args: ['tests/dictdoor_harness.py', 'fixture', TMP + '/fixture'], stdout: 'piped', stderr: 'piped'}).output();
  if (!fix.success) throw Error(td.decode(fix.stderr));
  const port = freePort();
  hub = new Deno.Command(PY, {args: ['tests/dictdoor_harness.py', 'serve', TMP + '/tree', String(port), TMP + '/fixture'],
    stdout: 'piped', stderr: 'piped'}).spawn();
  drain(hub.stdout, log); drain(hub.stderr, log);
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) {
    try { const r = await fetch(B + '/settings/reading-help/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    await new Promise(r => setTimeout(r, 150));
  }
  const search = async (lang, q) => {
    const j = await (await fetch(B + '/dictionary/api/search?lang=' + lang + '&q=' + encodeURIComponent(q))).json();
    return (j.entries || []).map(e => e.headword + ':' + (e.via || ''));
  };
  const before = {fa: await search('fa', 'کتاب‌ها'), it: await search('it', "l'casa")};
  assert(JSON.stringify(before.fa) === JSON.stringify(['کتاب:lemma']) && JSON.stringify(before.it) === JSON.stringify(['casa:peel']),
         'a) by default Persian is answered through the door\'s own route, Italian by the new lookup: ' + JSON.stringify(before));

  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const ctx = await browser.newContext({viewport: {width: 1280, height: 900}, serviceWorkers: 'block'});
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => route.abort());
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  // a language with nothing on the shelf is one line with Open: its card is where its choices are
  const openCards = async () => {
    for (const c of ['fa', 'it', 'en']) {
      const b = page.locator('button[data-open="' + c + '"]');
      await b.waitFor({timeout: 30000});
      await b.click();
      await page.locator('[data-lang-card="' + c + '"]').waitFor({timeout: 30000});
    }
  };
  await page.goto(B + '/settings/reading-help/');
  await openCards();
  const fa = page.locator('select[data-lookup="fa"]');
  await fa.waitFor({timeout: 30000});
  assert(await fa.inputValue() === 'established', 'a) Persian\'s line is on the established lookup by default');
  assert(/Dictionary lookup for Persian/.test(await page.locator('[data-lookup-line="fa"]').innerText()), 'a) the line says what it is');
  assert(await page.locator('select[data-lookup="it"]').count() === 1, 'a) Italian has its own line');
  assert(await page.locator('select[data-lookup="it"]').inputValue() === 'new', 'a) Italian\'s line is on the new lookup by default');
  assert(await page.locator('select[data-lookup="en"]').count() === 0, 'a) English, with no dictionary of its own, has none');
  const opts = await fa.locator('option').allInnerTexts();
  assert(/still being improved/.test(opts[1] || ''), 'a) the new one says it is still being improved: ' + opts[1]);

  let saved = page.waitForResponse(r => r.url().endsWith('/__prefs') && r.request().method() === 'POST');
  await fa.selectOption('new');
  assert((await saved).ok(), 'b) the choice is saved through /__prefs');
  const store = JSON.parse(await Deno.readTextFile(TMP + '/tree/config/prefs.json'));
  assert((store.settings['dict_lookup:fa'] || {}).v === 'new' && !store.settings['dict_lookup:it'],
         'b) the tree\'s prefs.json holds dict_lookup:fa = new, and nothing for Italian');
  const on = {fa: await search('fa', 'کتاب‌ها'), it: await search('it', "l'casa")};
  // the new lookup's own steps: its analyzer step where an analyzer is installed (the full set-up), else its peel
  assert(on.fa.length === 1 && /^کتاب:(analyzer|peel)$/.test(on.fa[0]) && on.fa[0] !== before.fa[0],
         'c) Persian is answered by the new lookup (its analyzer or its peel, no longer the door\'s own route): ' + on.fa);
  assert(JSON.stringify(on.it) === JSON.stringify(before.it), 'c) Italian, beside it, is untouched: ' + on.it);
  await page.reload();
  await openCards();
  await fa.waitFor();
  assert(await fa.inputValue() === 'new', 'c) the page shows the choice after a reload');

  saved = page.waitForResponse(r => r.url().endsWith('/__prefs') && r.request().method() === 'POST');
  await fa.selectOption('established');
  await saved;
  assert(JSON.stringify(await search('fa', 'کتاب‌ها')) === JSON.stringify(before.fa), 'd) the established one answers again');
  await new Promise(r => setTimeout(r, 300));
  assert(!errors.length, 'e) no page threw: ' + errors.join(' | '));
  assert(!/Traceback/.test(log.join('')), 'e) the server printed no traceback');
  console.log(`lookup_choice: ${passed} passed`);
} finally {
  if (browser) await browser.close();
  if (hub) { try { hub.kill('SIGTERM'); } catch (_) {} await hub.status; }
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
