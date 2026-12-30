// SPDX-License-Identifier: GPL-3.0-or-later
// Needs: dict:fa, dict:fr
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
//   c) a book's word panel and a video's (the app's sheet on a tap), under each of the three states: a chunk whose
//      single-word answers differ and one where they agree; the answer is the chosen lookup's, the control asks the
//      other, "both" draws the new one's under the established one only where they differ.
// THE TEST DATA is found by a search of the real dictionaries through the server, never written here: a word whose two
// answers differ and one whose answers agree (the door: from a list of common forms; the panels: every chunk of the
// fixture book and video in its sentence).  Shots into SHOTS.
//
//   CHROME_BIN=<chromium> PARSEH_PYTHON=<python> deno run --allow-all tests/lookup_both_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done, helper, skip, sleep, still, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
import { small } from './lib/targets.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const HOME = Deno.env.get('HOME');
const SHOTS = Deno.env.get('SHOTS') || await Deno.makeTempDir({prefix: 'parseh-shots-'});
const NEED = ['fa', 'fr'];
const holds = d => NEED.every(c => { try { return Deno.statSync(`${d}/dict/${c}.db`).isFile; } catch (_e) { return false; } });
const DATA = Deno.env.get('LOOKUP_DATA') || (holds(root) ? root : '');
await Deno.mkdir(SHOTS, {recursive: true});
const ok = (c, m, d) => check(!!c, m, d || undefined);
if (!DATA) skip(`no dictionaries here (${NEED.map(c => 'dict/' + c + '.db').join(', ')}: the full set-up's), and LOOKUP_DATA unset`);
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
// two trees, the computer's and the app's: each server its own choices, so that the two can be driven together
const TREES = [TMP + '/computer', TMP + '/app'];
const [MADE, MADE_APP] = await Promise.all(TREES.map(async t =>
  JSON.parse((await helper('the tree built', PY, ['tests/glossjob_harness.py', 'build', t, '--video', VSRC])).out.trim().split('\n').pop())));
const serve = async app => {
  const S = await startServer({harness: 'tests/glossjob_harness.py', args: ['serve', TREES[+app], '{port}', '--data', DATA, '--dict-only', ...(app ? ['--app'] : [])],
                               stdout: 'null'});
  return {B: S.base, stop: () => S.stop()};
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
// the theme is a synced setting (the app seeds its own palette): each light and dark pass sets it on both servers
const themeTo = async t => {
  for (const [B, cookie] of [[S.B, ''], [A.B, 'parseh_app_key=' + KEY]]) {
    const r = await fetch(B + '/__prefs', {method: 'POST', headers: {'Content-Type': 'application/json', ...(cookie ? {cookie} : {})},
      body: JSON.stringify({settings: {parseh_theme: {v: t, at: Date.now() / 1000}}, by: 'test'})});
    await r.text();
  }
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
  await themeTo(t);
  await ctx.addInitScript(th => { try { localStorage.setItem('parseh_theme', th); } catch (_e) { /* */ } }, t);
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
        ok(v === 'both' ? /both answers are given where they differ, the default one first/.test(said) && /take one: the default\./.test(said) && /a word\u2019s meaning in a book\u2019s or a video\u2019s panel/.test(said)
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
        ok(/The new lookup for French is complete: it is the default \(the new one here\); for a word you tap in a book or a video, the established one answers unless you choose \u201cnew\u201d or \u201cboth\u201d here, whatever its default elsewhere\./.test(await frs.innerText()),
           `computer ${t}: French's new lookup said complete, its panels held back: ${await frs.innerText()}`);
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
        ok(v === 'both' ? /both answers are given where they differ/.test(said) : new RegExp('looked up by the ' + (v === 'new' ? 'new' : 'established') + ' one').test(said),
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
    // the computer's server and the app's are two, each with its own choices: their passes go on together
    await Promise.all([[1280, false], [390, true]].map(async ([w, app]) => {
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
        if (app) { const s = await small(p, '[data-dd-lookups]'); ok(!s.length, `${name}: it is 48 px`, s.join(', ')); }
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
        await sleep(300);   // THE THING HELD: the answer drawn, nothing is added under it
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
    }));
  }

  // ================ c) THE WORD PANELS: a book's and a video's, 1280 and the app at 390, under each of the three states
  // the panels' single-word answer takes the lookup chosen (the owner's ruling of 12-26, "Look at it now"): a chunk
  // whose two lookups answer otherwise, and one where they agree, found by asking the server both ways
  const shot = (kind, w, t, app, what) => `${SHOTS}/${kind}-panel-${app ? 'app-390' : 'computer-1280'}-${t}-${what}.png`;
  // one panel, opened under one state: what it must show
  const panelSays = async (p, kind, where, state, differs, file) => {
    const got = await panel(p);
    ok(got, `${kind} ${where} "${state}": the word panel drawn`);
    if (!got) return;
    const used = state === 'new' ? 'new' : 'established', other = used === 'new' ? 'established' : 'new';
    const wrap = p.locator('.ddict [data-lookup-both]').first();
    if (state !== 'both' || differs) ok(await wrap.waitFor({timeout: 20000}).then(() => true, () => false) && await wrap.getAttribute('data-lookup-both') === used,
       `${kind} ${where} "${state}": the answer is the ${used} lookup's`);
    if (state === 'both') {
      if (differs) {
        ok(await p.locator('.ddict .lkb[data-lookup-also="new"] .lkb-head').waitFor({timeout: 20000}).then(() => true, () => false),
           `${kind} ${where} "both": where they differ, the new lookup's answer under the established one`);
        await readable(p, '.ddict .lkb-head', `${kind} ${where} "both": the other's label`);
      } else {
        await sleep(300);   // THE THING HELD: the panel drawn, nothing is added under it
        ok(await p.locator('.ddict .lkb-head, .ddict .lkb-same').count() === 0, `${kind} ${where} "both": they agree, nothing more`);
      }
    } else {
      const ask = p.locator('.ddict .lkb-ask').first();
      const there = await ask.waitFor({timeout: 20000}).then(() => true, () => false);
      ok(there, `${kind} ${where} "${state}": "What the other lookup finds" under the answer`);
      if (there) {
        await readable(p, '.ddict .lkb-ask', `${kind} ${where} "${state}": the control`);
        if (/app/.test(where)) { const s = await small(p, '.ddict'); ok(!s.length, `${kind} ${where} "${state}": every control of the panel is 48 px`, s.join(', ')); }
        await ask.click();
        await p.locator('.ddict .lkb-same, .ddict .lkb-head').first().waitFor({timeout: 60000}).catch(() => {});
        const cap = other === 'new' ? 'The new lookup' : 'The established lookup';
        if (differs) ok(await p.locator('.ddict .lkb-head').first().innerText().catch(() => '') === cap + ' finds:',
                        `${kind} ${where} "${state}": pressed, "${cap} finds:" and its rows`);
        else ok(await p.locator('.ddict .lkb-same').first().innerText().catch(() => '') === cap + ' finds the same.',
                `${kind} ${where} "${state}": pressed, "${cap} finds the same."`);
        await readable(p, differs ? '.ddict .lkb-head' : '.ddict .lkb-same', `${kind} ${where} "${state}": the answer`);
      }
    }
    await p.locator('.ddict .lkb').first().scrollIntoViewIfNeeded().catch(() => {});
    await p.screenshot({path: file});
  };
  const pickBook = async p => p.evaluate(async () => {
    const out = {differ: -1, agree: -1, asked: 0, text: ''};
    for (const el of document.querySelectorAll('.p1 [data-c]')) {
      const n = +el.dataset.c, s = SRC[n] || [];
      if (!s[1] || s[4]) continue;               // a chunk nobody has written a vocabulary line for: its cloud is the dictionary's
      out.asked++;
      const j = await (await fetch('__lookup', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: s[1], sentence: chunkCtx(n).sentence || '', lookup: 'other'})})).json();
      if (!j.also || !(j.words || []).some(w => (w.hits || []).length)) continue;
      if (!j.also.same && out.differ < 0) { out.differ = n; out.text = s[1]; }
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
    ok(P.agree >= 0 && P.differ >= 0, 'the book: a chunk whose two lookups differ and one where they agree, found by a search');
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
    return p;
  };
  for (const t of ['light', 'dark']) {
    // the computer's server and the app's are two, each with its own choices: their passes go on together
    await Promise.all([[1280, false], [390, true]].map(async ([w, app]) => {
      const B = app ? A.B : S.B, cookie = app ? COOKIE : '', where = `${app ? 'app' : 'computer'} ${w} ${t}`;
      for (const state of ['established', 'new', 'both']) {
        await choose(B, 'fa', state, cookie);
        for (const [n, differs] of [[P.differ, true], [P.agree, false]]) {
          if (n < 0) continue;
          const p = await bookPanel(w, t, app, n);
          await panelSays(p, 'book', where, state, differs, shot('book', w, t, app, `${state}-${differs ? 'differ' : 'same'}`));
          await p.context().close();
        }
      }
      await choose(B, 'fa', 'established', cookie);
    }));
  }
  // the app's edit sheet: ✎, the chunk's sheet, More…, Look it up… -- the computer's lookup in a sheet, its answer
  // drawn by the same code under the same rule (lib/appmedia.js)
  const inSheet = async (p, label) => {
    const find = () => p.evaluate(([l]) => { const all = [...document.querySelectorAll('.dk-sheet.dk-in')]; const sh = all[all.length - 1]; if (!sh) return null;
      const b = [...sh.querySelectorAll('button')].find(x => x.textContent.trim().startsWith(l)); if (!b) return null;
      b.id = b.id || 'lkb-' + Math.random().toString(36).slice(2); return b.id; }, [label]);
    // the sheet that holds it in front, and at rest: a tap on one still sliding in lands beside its button
    const id = await until(find, `the sheet's «${label}»`, {ms: 10000}).catch(() => null);
    if (!id) return false;
    await still(() => p.locator('#' + id).boundingBox(), `the sheet with «${label}» at rest`, {quiet: 250});
    await p.locator('#' + id).tap(); return true;
  };
  for (const t of ['light', 'dark']) {
    if (P.differ < 0) break;
    for (const state of ['established', 'both']) {
      await choose(A.B, 'fa', state, COOKIE);
      const p = await page(390, t, true), where = `app 390 ${t}`;
      await p.goto(A.B + MADE.book + '/reader/');
      const on = await p.waitForFunction(() => window.ParsehAppMedia && document.querySelector('#am-edit'), null, {timeout: 30000}).then(() => true, () => false);
      ok(on, `edit sheet ${where}: the app's ✎ is there`);
      if (!on) { await p.context().close(); continue; }
      await p.evaluate(n => { document.querySelector('#am-edit').click(); ParsehAppMedia.openChunk(n); }, P.differ);
      const opened = await p.waitForSelector('.am-chunk.dk-in', {timeout: 15000}).then(() => true, () => false)
        && await inSheet(p, 'More…') && await inSheet(p, 'Look it up');
      ok(opened, `edit sheet ${where} "${state}": the chunk's sheet, More…, Look it up…`);
      const sh = p.locator('.am-lookup.dk-in');
      const drawn = opened && await sh.locator('[data-lookup-both]').first().waitFor({timeout: 30000}).then(() => true, () => false);
      ok(drawn && await sh.locator('[data-lookup-both]').first().getAttribute('data-lookup-both') === 'established',
         `edit sheet ${where} "${state}": the answer is the established lookup's`);
      if (drawn && state === 'both') {
        ok(await sh.locator('.lkb[data-lookup-also="new"] .lkb-head').count() === 1, `edit sheet ${where} "both": the new lookup's answer under it`);
        await readable(p, '.am-lookup.dk-in .lkb-head', `edit sheet ${where} "both": the other's label`);
      } else if (drawn) {
        const ask = sh.locator('.lkb-ask').first();
        ok(await ask.count() === 1, `edit sheet ${where} "established": "What the other lookup finds"`);
        await readable(p, '.am-lookup.dk-in .lkb-ask', `edit sheet ${where}: the control`);
        await ask.tap();
        ok(await sh.locator('.lkb-head').first().waitFor({timeout: 30000}).then(() => true, () => false) &&
           await sh.locator('.lkb-head').first().innerText() === 'The new lookup finds:', `edit sheet ${where}: pressed, "The new lookup finds:"`);
        // its rows are English lines around the word: left to right, the word isolated (never a line turned round by it)
        const dirs = await sh.locator('.lkb-row > div:not(.lkb-hw):not(.lkb-dim)').evaluateAll(es => es.map(e => getComputedStyle(e).direction + ':' + !!e.querySelector('bdi')));
        ok(dirs.length > 0 && dirs.every(d => d === 'ltr:true'), `edit sheet ${where}: the other's rows read left to right, the word in its own (${dirs.join(' ')})`);
      }
      await sh.locator('.lkb').first().scrollIntoViewIfNeeded().catch(() => {});
      await p.screenshot({path: `${SHOTS}/edit-sheet-app-390-${t}-${state}.png`});
      await p.context().close();
    }
    await choose(A.B, 'fa', 'established', COOKIE);
  }
  // the player: its captions' phrases asked both ways through the server
  {
    // the fixture video's phrases are all answered alike by the two lookups: the copy in the tree is given, as its
    // second segment's first phrase, the book's chunk the search found answered otherwise (the player reads its
    // annotations as it is served)
    if (P.text) {
      for (const made of [MADE, MADE_APP]) {
        const f = `${made.video_dir}/annotations.json`, ann = JSON.parse(await Deno.readTextFile(f));
        Object.assign(ann.segments[1].chunks[0], {fa: P.text, tr: '', en: '', voc: ''});
        await Deno.writeTextFile(f, JSON.stringify(ann));
      }
    }
    await choose(S.B, 'fa', 'established', '');
    const open = async (w, t, app, at) => {
      const B = app ? A.B : S.B;
      const p = await page(w, t, app);
      await p.addInitScript(() => { try { localStorage.setItem('yt_dict', '1'); } catch (_e) { /* */ } });
      await p.goto(B + '/youtube/v/' + MADE.video + '/');
      await p.waitForSelector('#segs .seg .w', {timeout: 60000});
      if (at) {
        const x = p.locator(`#segs .seg[data-i="${at[0]}"] .w[data-j="${at[1]}"]`).first();
        await x.scrollIntoViewIfNeeded();
        if (app) await x.tap(); else await x.hover();
      }
      return p;
    };
    const p0 = await open(1280, 'light', false);
    const V = await p0.evaluate(async id => {
      const out = {differ: null, agree: null, asked: 0};
      for (const seg of document.querySelectorAll('#segs .seg')) {
        for (const w of seg.querySelectorAll('.w[data-j]')) {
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
        if (out.asked > 400) break;
      }
      return out;
    }, MADE.video);
    await p0.context().close();
    console.log(`the video's data: ${V.asked} phrases asked; differ ${V.differ}, agree ${V.agree}`);
    ok(!!V.agree && !!V.differ, 'the video: a phrase whose two lookups differ and one where they agree, found by a search');
    for (const t of ['light', 'dark']) {
      // the computer's server and the app's are two, each with its own choices: their passes go on together
      await Promise.all([[1280, false], [390, true]].map(async ([w, app]) => {
        const B = app ? A.B : S.B, cookie = app ? COOKIE : '', where = `${app ? 'app' : 'computer'} ${w} ${t}`;
        for (const state of ['established', 'new', 'both']) {
          await choose(B, 'fa', state, cookie);
          for (const [at, differs] of [[V.differ, true], [V.agree, false]]) {
            if (!at) continue;
            const p = await open(w, t, app, at);
            await panelSays(p, 'player', where, state, differs, shot('player', w, t, app, `${state}-${differs ? 'differ' : 'same'}`));
            await p.context().close();
          }
        }
        await choose(B, 'fa', 'established', cookie);
      }));
    }
  }
  ok(!errors.length, 'no page errors' + (errors.length ? ': ' + errors.join(' | ') : ''));
} finally {
  await br.close();
  await S.stop(); await A.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();
