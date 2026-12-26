// SPDX-License-Identifier: GPL-3.0-or-later
// tests/lookup_both_pages.mjs -- the lookup choice in three states and both lookups at hand (a0.8.7, the owner's order
// of 12-26; lib/lookupboth.py, lib/lookupboth.js).  Driven on the real server (tests/glossjob_harness.py serve: every
// store in a temporary tree) with real dictionaries linked in read only (LOOKUP_DATA, default lane core's cache, its
// dict/ alone: --dict-only), at 1280 on the computer and at 390 in the app, light and dark:
//   a) Settings -> Reading help (computer) and Settings -> Languages (app): three states, each kept and shown, its one
//      sentence, and whether the language's new lookup is complete;
//   b) the Dictionary door's search, Persian (new lookup off, unfinished) and French (on, complete): under "the
//      established one", the control asks the other lookup there and then and draws what it finds, or "finds the
//      same"; under "both", the other's entries beside where they differ and nothing more where they agree; English
//      (no new lookup data at all) has no control;
//   c) a book's word panel and a video's, under "both" and under "the established one" (the control), and the app's
//      sheet on a tap.
// THE TEST DATA is found by a search of the real dictionaries through the server, never written here: a word whose two
// answers differ and one whose answers agree (the door: from a list of common forms; the panels: every chunk of the
// fixture book and video in its sentence).  Shots into SHOTS (default ~/.cache/parseh-a087-lookup-both/shots).
//
//   CHROME_BIN=<chromium> PARSEH_PYTHON=<python> deno run --allow-all tests/lookup_both_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
const HOME = Deno.env.get('HOME');
const SHOTS = Deno.env.get('SHOTS') || HOME + '/.cache/parseh-a087-lookup-both/shots';
const DATA = Deno.env.get('LOOKUP_DATA') || HOME + '/.cache/parseh-a087-core';
await Deno.mkdir(SHOTS, {recursive: true});
let passed = 0, failed = 0;
const ok = (c, m) => { if (c) { passed++; console.log('ok   ' + m); } else { failed++; console.log('FAIL ' + m); } };
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const errors = [];

const TMP = await Deno.makeTempDir({prefix: 'parseh-lookup-both-'});
// the fixture video with its vocabulary lines left out (a copy in the tree): a phrase nobody has written one for opens
// the dictionary's cloud on a computer, as an unglossed chunk of the book does
const VSRC = `${TMP}/src/persian/fA6bK2mQ8sT`;
await Deno.mkdir(VSRC, {recursive: true});
for await (const f of Deno.readDir('tests/fixtures/videos/persian/fA6bK2mQ8sT'))
  if (f.isFile) await Deno.copyFile(`tests/fixtures/videos/persian/fA6bK2mQ8sT/${f.name}`, `${VSRC}/${f.name}`);
{
  const ann = JSON.parse(await Deno.readTextFile(`${VSRC}/annotations.json`));
  for (const g of ann.segments || []) for (const c of g.chunks || []) c.voc = '';
  await Deno.writeTextFile(`${VSRC}/annotations.json`, JSON.stringify(ann));
}
const b = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP, '--video', VSRC], stdout: 'piped', stderr: 'piped'}).output();
if (!b.success) throw Error(td.decode(b.stderr));
const MADE = JSON.parse(td.decode(b.stdout).trim().split('\n').pop());
const serve = async app => {
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port), '--data', DATA, '--dict-only',
                                           ...(app ? ['--app'] : [])], stdout: 'null', stderr: 'null'}).spawn();
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
  return {B, stop: async () => { hub.kill('SIGTERM'); await hub.status; }};
};
const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
  return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
const ratio = (a, b2) => { const x = lum(a), y = lum(b2); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const inkOf = (p, sel) => p.evaluate(s => {
  const e = document.querySelector(s); if (!e) return null;
  let g = e; let bg = 'rgba(0, 0, 0, 0)';
  while (g && /rgba\(0, 0, 0, 0\)|transparent/.test(bg)) { bg = getComputedStyle(g).backgroundColor; g = g.parentElement; }
  return {ink: getComputedStyle(e).color, bg: /rgba\(0, 0, 0, 0\)/.test(bg) ? 'rgb(255, 255, 255)' : bg};
}, sel);
const readable = async (p, sel, what) => {
  const i = await inkOf(p, sel);
  if (!i) { ok(false, `${what}: ${sel} is there to be read`); return; }
  const r = ratio(i.ink, i.bg);
  ok(r >= 4.5, `${what}: readable, ${r.toFixed(1)}:1`);
};
const choose = async (B, code, v, cookie) => {
  const r = await fetch(B + '/__prefs', {method: 'POST', headers: {'Content-Type': 'application/json', ...(cookie ? {cookie} : {})},
    body: JSON.stringify({settings: {['dict_lookup:' + code]: {v, at: Date.now() / 1000}}, by: 'test'})});
  await r.text();
};
const prefOf = async (B, code, cookie) => {
  const j = await (await fetch(B + '/__prefs', {headers: cookie ? {cookie} : {}})).json().catch(() => ({}));
  return ((j.settings || {})['dict_lookup:' + code] || {}).v || '';
};

const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
const S = await serve(false), A = await serve(true);
const COOKIE = 'parseh_app_key=' + KEY;
const page = async (w, t, app) => {
  const ctx = await br.newContext({viewport: {width: w, height: w < 600 ? 844 : 900}, colorScheme: t, serviceWorkers: 'block',
                                   ...(w < 600 ? {isMobile: true, hasTouch: true} : {})});
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: A.B}]);
  const p = await ctx.newPage();
  p.on('pageerror', e => errors.push(`${w} ${t}${app ? ' app' : ''}: ` + e.message));
  return p;
};
// the dictionary's block of an open cloud or sheet; where the cloud shows the chunk's gloss first (the app's tap), its
// dictionary button is pressed, as a person would
const DD = '#cloud:not([hidden]) .ddict, .m-dsheet .ddict';
const panel = async p => {
  if (await p.waitForSelector(DD, {timeout: 8000}).then(() => true, () => false)) return true;
  const btn = p.locator('#cloud:not([hidden]) .mkdict:visible, .m-dsheet .mkdict:visible').first();
  if (await btn.count()) await btn.click();
  const got = await p.waitForSelector(DD, {timeout: 60000}).then(() => true, () => false);
  if (!got) console.log('  the panel: ' + JSON.stringify(await p.evaluate(() => ({cloud: ((document.querySelector('#cloud') || {}).innerHTML || 'none').slice(0, 600),
    hidden: (document.querySelector('#cloud') || {}).hidden, sheet: ((document.querySelector('.m-dsheet') || {}).innerHTML || 'none').slice(0, 300)}))));
  return got;
};
const search = async (B, lang, q, lookup) => {
  const u = `${B}/dictionary/api/search?lang=${lang}&q=${encodeURIComponent(q)}` + (lookup ? '&lookup=' + lookup : '');
  return (await fetch(u)).json();
};

try {
  // ---------------- the test data: the door's words, by a search of the real dictionaries
  const CANDS = {fa: ['کتاب', 'خانه', 'میروم', 'دیدم', 'کتابها', 'دوستانم', 'رفتند'],
                 fr: ['allait', 'maison', 'mangeons', 'livres', 'chevaux', 'yeux']};
  const DOOR = {};
  for (const [lang, ws] of Object.entries(CANDS)) {
    DOOR[lang] = {};
    for (const w of ws) {
      const j = await search(S.B, lang, w, 'other');
      if (!j.also || !(j.entries || []).length) continue;
      if (!j.also.same && !DOOR[lang].differ) DOOR[lang].differ = w;
      if (j.also.same && !DOOR[lang].agree) DOOR[lang].agree = w;
    }
    console.log(`the door's data, ${lang}: differ ${DOOR[lang].differ}, agree ${DOOR[lang].agree}`);
    ok(DOOR[lang].differ && DOOR[lang].agree, `${lang}: a word whose two lookups differ at the door and one whose agree, found by a search`);
  }
  const en = await search(S.B, 'en', 'houses', 'other');
  ok(en.lookups && en.lookups.has === false && !en.also, `English (no new lookup data): the door's answer says so and carries no other answer`);

  for (const t of ['light', 'dark']) {
    // ================ a) SETTINGS, the computer at 1280
    {
      const p = await page(1280, t);
      await p.goto(S.B + '/settings/reading-help/');
      const open = p.locator('button[data-open="fa"]');
      if (await open.waitFor({timeout: 15000}).then(() => true, () => false)) await open.click();
      const sel = p.locator('select[data-lookup="fa"]');
      await sel.waitFor({timeout: 30000});
      const opts = await sel.locator('option').evaluateAll(os => os.map(o => o.value + '=' + o.textContent));
      ok(opts.length === 3 && /^established=/.test(opts[0]) && /^new=/.test(opts[1]) && opts[2] === 'both=both', `computer ${t}: three states offered (${opts.join(' | ')})`);
      ok(await sel.inputValue() === 'established', `computer ${t}: none chosen, Persian's default shown (${await sel.inputValue()})`);
      let said = (await p.locator('[data-lookup-said="fa"]').innerText()).replace(/\s+/g, ' ');
      ok(/not finished yet: the established one is the default/.test(said), `computer ${t}: Persian's new lookup said unfinished: ${said}`);
      for (const v of ['both', 'new', 'established']) {
        const saved = p.waitForResponse(r => r.url().endsWith('/__prefs') && r.request().method() === 'POST');
        await p.locator('select[data-lookup="fa"]').selectOption(v); await saved;
        ok(await prefOf(S.B, 'fa') === v, `computer ${t}: "${v}" kept (prefs dict_lookup:fa = ${await prefOf(S.B, 'fa')})`);
        await p.reload();
        if (await p.locator('button[data-open="fa"]').waitFor({timeout: 15000}).then(() => true, () => false)) await p.locator('button[data-open="fa"]').click();
        await p.locator('select[data-lookup="fa"]').waitFor({timeout: 30000});
        ok(await p.locator('select[data-lookup="fa"]').inputValue() === v, `computer ${t}: "${v}" shown as chosen after a reload`);
        said = (await p.locator('[data-lookup-said="fa"]').innerText()).replace(/\s+/g, ' ');
        ok(v === 'both' ? /both answers are shown where they differ, the established one first/.test(said) && /take one: the established one, the default/.test(said)
                        : new RegExp('looked up by the ' + (v === 'new' ? 'new' : 'established') + ' one').test(said) && /What the other lookup finds/.test(said),
           `computer ${t}: "${v}" said in one sentence: ${said}`);
        if (v === 'both') {
          await readable(p, '[data-lookup-said="fa"]', `computer ${t}: the sentence`);
          await p.locator('[data-lookup-line="fa"]').scrollIntoViewIfNeeded();
          await p.screenshot({path: `${SHOTS}/settings-computer-1280-${t}-persian-both.png`});
        }
      }
      // a language whose new lookup is complete says so
      const fo = p.locator('button[data-open="fr"]');
      if (await fo.count()) await fo.click();
      const frs = p.locator('[data-lookup-said="fr"]');
      if (await frs.waitFor({timeout: 10000}).then(() => true, () => false))
        ok(/The new lookup for French is complete: it is the default/.test(await frs.innerText()), `computer ${t}: French's new lookup said complete`);
      else ok(false, `computer ${t}: French's lookup line is there`);
      ok(await p.locator('[data-lookup-rule="tr"]').count() <= 1, `computer ${t}: the "with analyzer" line is kept`);
      await p.context().close();
    }
    // ================ a) SETTINGS, the app at 390
    {
      const p = await page(390, t, true);
      await p.goto(A.B + '/m/settings/languages/');
      const chip = v => p.locator(`[data-lookup-set="fa:${v}"]`);
      await chip('both').waitFor({timeout: 30000});
      const chips = await p.locator('[data-lookup-set^="fa:"]').evaluateAll(es => es.map(e => e.getAttribute('data-lookup-set') + '=' + e.textContent));
      ok(chips.length === 3 && /fa:both=Both/.test(chips[2]), `app ${t}: three states offered (${chips.join(' | ')})`);
      for (const v of ['both', 'new', 'established']) {
        await chip(v).click();
        await p.waitForFunction(v2 => { const c = document.querySelector(`[data-lookup-set="fa:${v2}"]`); return c && c.getAttribute('aria-checked') === 'true'; }, v, {timeout: 15000});
        ok(await prefOf(A.B, 'fa', COOKIE) === v, `app ${t}: "${v}" kept (${await prefOf(A.B, 'fa', COOKIE)})`);
        const said = (await p.locator('[data-lookup-said="fa"]').innerText()).replace(/\s+/g, ' ');
        ok(v === 'both' ? /both answers are shown where they differ/.test(said) : new RegExp('looked up by the ' + (v === 'new' ? 'new' : 'established') + ' one').test(said),
           `app ${t}: "${v}" shown as chosen, said: ${said}`);
        if (v === 'both') {
          await readable(p, '[data-lookup-said="fa"]', `app ${t}: the sentence`);
          const bx = await p.locator('[data-lookup-said="fa"]').boundingBox();
          ok(bx && bx.x >= 0 && bx.x + bx.width <= 390, `app ${t}: the sentence inside the window`);
          await p.locator('[data-lookup-said="fa"]').scrollIntoViewIfNeeded();
          await p.screenshot({path: `${SHOTS}/settings-app-390-${t}-persian-both.png`});
        }
      }
      await p.context().close();
    }

    // ================ b) THE DICTIONARY DOOR, 1280 and the app at 390
    for (const [w, app] of [[1280, false], [390, true]]) {
      const B = app ? A.B : S.B, cookie = app ? COOKIE : '';
      for (const lang of ['fa', 'fr']) {
        const D = DOOR[lang];
        if (!D.differ || !D.agree) continue;
        const name = `door ${lang} ${w} ${t}`;
        // the established lookup chosen: the control, on demand
        await choose(B, lang, 'established', cookie);
        const p = await page(w, t, app);
        await p.goto(`${B}/dictionary/${lang}/?q=${encodeURIComponent(D.differ)}`);
        const ask = p.locator('[data-dd-lookups] .lkb-ask');
        const there = await ask.waitFor({timeout: 60000}).then(() => true, () => false);
        ok(there, `${name}: "What the other lookup finds" under the answer for ${D.differ}` + (there ? '' : ' -- ' + JSON.stringify(await p.evaluate(async () => ({
          lb: !!window.ParsehLookupBoth, box: (document.querySelector('[data-dd-lookups]') || {}).outerHTML || 'none',
          pref: ((await (await fetch('/__prefs')).json()).settings || {}), root: document.getElementById('dd-root').textContent.slice(0, 200)})))));
        if (!there) { await p.context().close(); continue; }
        await readable(p, '[data-dd-lookups] .lkb-ask', `${name}: the control`);
        await ask.click();
        await p.locator('[data-dd-lookups] .lkb-head, [data-dd-lookups] .lkb-same').first().waitFor({timeout: 60000});
        const head = await p.locator('[data-dd-lookups] .lkb-head').innerText().catch(() => '');
        ok(/^The new lookup finds:$/.test(head) && await p.locator('[data-dd-lookups] .lkb-row').count() > 0,
           `${name}: pressed, the new lookup's entries drawn there (${head}; ${await p.locator('[data-dd-lookups] .lkb-row').count()} rows)`);
        await readable(p, '[data-dd-lookups] .lkb-head', `${name}: the other's heading`);
        await p.locator('[data-dd-lookups]').scrollIntoViewIfNeeded();
        await p.screenshot({path: `${SHOTS}/door-${app ? 'app-390' : 'computer-1280'}-${t}-${lang}-established-asked-differ.png`});
        await p.goto(`${B}/dictionary/${lang}/?q=${encodeURIComponent(D.agree)}`);
        await p.locator('[data-dd-lookups] .lkb-ask').waitFor({timeout: 60000});
        await p.locator('[data-dd-lookups] .lkb-ask').click();
        await p.locator('[data-dd-lookups] .lkb-same').waitFor({timeout: 60000}).catch(() => {});
        ok(/^The new lookup finds the same\.$/.test(await p.locator('[data-dd-lookups] .lkb-same').innerText().catch(() => '')),
           `${name}: pressed for ${D.agree}, "The new lookup finds the same."`);
        await p.screenshot({path: `${SHOTS}/door-${app ? 'app-390' : 'computer-1280'}-${t}-${lang}-established-asked-same.png`});
        // both chosen: the other's entries beside where they differ, nothing where they agree
        await choose(B, lang, 'both', cookie);
        await p.goto(`${B}/dictionary/${lang}/?q=${encodeURIComponent(D.differ)}`);
        const other = lang === 'fa' ? 'new' : 'established';
        ok(await p.locator(`[data-dd-lookups] .lkb[data-lookup-also="${other}"] .lkb-head`).waitFor({timeout: 60000}).then(() => true, () => false),
           `${name}: "both", ${D.differ}: the ${other} lookup's entries beside, unasked`);
        ok(await p.locator('[data-dd-lookups] .lkb-ask').count() === 0, `${name}: "both": no control, the answer is there`);
        await p.locator('[data-dd-lookups]').scrollIntoViewIfNeeded();
        await p.screenshot({path: `${SHOTS}/door-${app ? 'app-390' : 'computer-1280'}-${t}-${lang}-both-differ.png`});
        if (app) {
          const bx = await p.locator('[data-dd-lookups] .lkb').boundingBox();
          ok(bx && bx.x >= 0 && bx.x + bx.width <= 390.5, `${name}: the block inside the window`);
        }
        await p.goto(`${B}/dictionary/${lang}/?q=${encodeURIComponent(D.agree)}`);
        await p.locator('.dd-dict').first().waitFor({timeout: 60000});
        await sleep(300);
        ok(await p.locator('[data-dd-lookups] .lkb').count() === 0, `${name}: "both", ${D.agree}: they agree, one answer and nothing more`);
        await choose(B, lang, lang === 'fa' ? 'established' : 'new', cookie);
        await p.context().close();
      }
      // English: no new lookup data, no control
      const p = await page(w, t, app);
      await p.goto(`${B}/dictionary/en/?q=houses`);
      await p.locator('#dd-root').waitFor({timeout: 30000});
      await p.waitForFunction(() => !/Looking for/.test(document.getElementById('dd-root').textContent), null, {timeout: 60000}).catch(() => {});
      ok(await p.locator('.lkb').count() === 0, `door en ${w} ${t}: English, no new lookup to compare: no control`);
      await p.context().close();
    }
  }

  // ================ c) THE WORD PANELS: a book's and a video's, 1280 and the app at 390
  // the panels' data: every chunk of the fixture book in its sentence, asked both ways through the server
  const pickBook = async p => p.evaluate(async () => {
    const out = {differ: -1, agree: -1, asked: 0};
    for (const el of document.querySelectorAll('.p1 [data-c]')) {
      const n = +el.dataset.c, s = SRC[n] || [];
      if (!s[1] || s[4]) continue;               // a chunk nobody has written a vocabulary line for: its cloud is the dictionary's
      out.asked++;
      const j = await (await fetch('__lookup', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: s[1], sentence: chunkCtx(n).sentence || '', lookup: 'other'})})).json();
      if (!j.also || !(j.words || []).some(w => (w.hits || []).length)) continue;
      if (!j.also.same && out.differ < 0) out.differ = n;
      if (j.also.same && out.agree < 0) out.agree = n;
      if (out.differ >= 0 && out.agree >= 0) break;
    }
    return out;
  });
  await choose(S.B, 'fa', 'established', '');
  let P = null;
  {
    const p = await page(1280, 'light');
    await p.goto(S.B + MADE.book + '/reader/');
    await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready, null, {timeout: 60000});
    P = await pickBook(p);
    console.log(`the book's data: ${P.asked} chunks asked; differ ${P.differ}, agree ${P.agree}`);
    ok(P.agree >= 0, 'the book: a chunk whose two lookups agree, found by a search');
    if (P.differ < 0) console.log('NOT DRIVEN: no chunk of the fixture book whose two lookups differ in the panel (the panel reads the bilingual dictionary; the choice reaches it only through the sentence\'s units)');
    await p.context().close();
  }
  const bookPanel = async (w, t, app, n) => {
    const B = app ? A.B : S.B;
    const p = await page(w, t, app);
    await p.goto(B + MADE.book + '/reader/');
    await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready, null, {timeout: 60000});
    await p.evaluate(() => { try { setHover(true); } catch (_e) { /* */ } dictSwitch(DICT, dictBtn, 'dict', true); });
    const x = p.locator(`.p1 [data-c="${n}"]`);
    await x.scrollIntoViewIfNeeded();
    if (app) await x.tap(); else await x.hover();
    const got = await panel(p);
    return {p, got};
  };
  for (const t of ['light', 'dark']) {
    for (const [w, app] of [[1280, false], [390, true]]) {
      const B = app ? A.B : S.B, cookie = app ? COOKIE : '', where = `${app ? 'app' : 'computer'} ${w} ${t}`;
      // the established lookup chosen (Persian's default): the control, pressed
      await choose(B, 'fa', 'established', cookie);
      {
        const {p, got} = await bookPanel(w, t, app, P.agree);
        ok(got, `book ${where}: the word panel drawn`);
        const ask = p.locator('.ddict .lkb-ask').first();
        const has = await ask.waitFor({timeout: 20000}).then(() => true, () => false);
        ok(has, `book ${where}: "What the other lookup finds" under the dictionary's answer`);
        if (!has) { await p.context().close(); continue; }
        await readable(p, '.ddict .lkb-ask', `book ${where}: the control`);
        await p.locator('.ddict .lkb').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/book-panel-${app ? 'app-390' : 'computer-1280'}-${t}-established-control.png`});
        await ask.click();
        await p.locator('.ddict .lkb-same, .ddict .lkb-head').first().waitFor({timeout: 60000}).catch(() => {});
        ok(/^The new lookup finds the same\.$/.test(await p.locator('.ddict .lkb-same').first().innerText().catch(() => '')),
           `book ${where}: pressed, "The new lookup finds the same." for chunk ${P.agree}`);
        await readable(p, '.ddict .lkb-same', `book ${where}: the answer`);
        await p.locator('.ddict .lkb').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/book-panel-${app ? 'app-390' : 'computer-1280'}-${t}-established-asked-same.png`});
        await p.context().close();
      }
      // both chosen: where they agree, one answer and nothing more; where they differ, the other beside
      await choose(B, 'fa', 'both', cookie);
      {
        const {p, got} = await bookPanel(w, t, app, P.agree);
        ok(got && await p.locator('.ddict .lkb').count() === 0, `book ${where}: "both", chunk ${P.agree}: they agree, no extra block`);
        await p.locator('.ddict .lkb').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/book-panel-${app ? 'app-390' : 'computer-1280'}-${t}-both-same.png`});
        await p.context().close();
      }
      if (P.differ >= 0) {
        const {p} = await bookPanel(w, t, app, P.differ);
        ok(await p.locator('.ddict .lkb[data-lookup-also="new"] .lkb-head').waitFor({timeout: 20000}).then(() => true, () => false),
           `book ${where}: "both", chunk ${P.differ}: the new lookup's answer beside`);
        await p.locator('.ddict .lkb').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/book-panel-${app ? 'app-390' : 'computer-1280'}-${t}-both-differ.png`});
        await p.context().close();
      }
      await choose(B, 'fa', 'established', cookie);
    }
  }
  // the player: its captions' phrases asked both ways through the server
  {
    await choose(S.B, 'fa', 'established', '');
    const open = async (w, t, app) => {
      const B = app ? A.B : S.B;
      const p = await page(w, t, app);
      await p.addInitScript(() => { try { localStorage.setItem('yt_dict', '1'); } catch (_e) { /* */ } });
      await p.goto(B + '/youtube/v/' + MADE.video + '/');
      await p.waitForSelector('#segs .seg .w', {timeout: 60000});
      return p;
    };
    const p0 = await open(1280, 'light', false);
    const V = await p0.evaluate(async id => {
      const out = {differ: null, agree: null, asked: 0};
      for (const seg of document.querySelectorAll('#segs .seg')) {
        const ws = [...seg.querySelectorAll('.w[data-j]')];
        for (const w of ws) {
          const text = (w.querySelector('.fa') || w).textContent.trim();
          if (!text) continue;
          out.asked++;
          const j = await (await fetch('/youtube/api/lookup', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({video: id, text, register: 'spoken', lookup: 'other'})})).json();
          if (!j.also || !(j.words || []).some(x => (x.hits || []).length)) continue;
          const at = [seg.dataset.i, w.dataset.j];
          if (!j.also.same && !out.differ) out.differ = at;
          if (j.also.same && !out.agree) out.agree = at;
        }
        if (out.differ && out.agree) break;
        if (out.asked > 200) break;
      }
      return out;
    }, MADE.video);
    await p0.context().close();
    console.log(`the video's data: ${V.asked} phrases asked; differ ${V.differ}, agree ${V.agree}`);
    ok(!!V.agree, 'the video: a phrase whose two lookups agree, found by a search');
    if (!V.differ) console.log('NOT DRIVEN: no phrase of the fixture video whose two lookups differ in the panel');
    for (const t of ['light', 'dark']) {
      for (const [w, app] of [[1280, false], [390, true]]) {
        const B = app ? A.B : S.B, cookie = app ? COOKIE : '', where = `${app ? 'app' : 'computer'} ${w} ${t}`;
        if (!V.agree) break;
        await choose(B, 'fa', 'established', cookie);
        const p = await open(w, t, app);
        const x = p.locator(`#segs .seg[data-i="${V.agree[0]}"] .w[data-j="${V.agree[1]}"]`).first();
        await x.scrollIntoViewIfNeeded();
        if (app) await x.tap(); else await x.hover();
        const got = await panel(p);
        ok(got, `player ${where}: the word panel drawn`);
        const ask = p.locator('.ddict .lkb-ask').first();
        const has = await ask.waitFor({timeout: 20000}).then(() => true, () => false);
        ok(has, `player ${where}: "What the other lookup finds" under the dictionary's answer`);
        if (!has) { await p.context().close(); continue; }
        await readable(p, '.ddict .lkb-ask', `player ${where}: the control`);
        await ask.click();
        await p.locator('.ddict .lkb-same, .ddict .lkb-head').first().waitFor({timeout: 60000}).catch(() => {});
        ok(/^The new lookup finds the same\.$/.test(await p.locator('.ddict .lkb-same').first().innerText().catch(() => '')),
           `player ${where}: pressed, "The new lookup finds the same."`);
        await p.locator('.ddict .lkb').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/player-panel-${app ? 'app-390' : 'computer-1280'}-${t}-established-asked-same.png`});
        await p.context().close();
        await choose(B, 'fa', 'both', cookie);
        const q = await open(w, t, app);
        const y = q.locator(`#segs .seg[data-i="${V.agree[0]}"] .w[data-j="${V.agree[1]}"]`).first();
        await y.scrollIntoViewIfNeeded();
        if (app) await y.tap(); else await y.hover();
        const got2 = await panel(q);
        await sleep(300);
        ok(got2 && await q.locator('.ddict .lkb').count() === 0, `player ${where}: "both": they agree, no extra block`);
        await q.screenshot({path: `${SHOTS}/player-panel-${app ? 'app-390' : 'computer-1280'}-${t}-both-same.png`});
        await q.context().close();
        await choose(B, 'fa', 'established', cookie);
      }
    }
  }
  ok(!errors.length, 'no page errors' + (errors.length ? ': ' + errors.join(' | ') : ''));
} finally {
  await br.close();
  await S.stop(); await A.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\nlookup_both_pages: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
if (failed) Deno.exit(1);
