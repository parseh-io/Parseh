// SPDX-License-Identifier: GPL-3.0-or-later
// tests/lookup_rule_pages.mjs -- a language whose row is "with analyzer" (lib/languages.json "new_lookup"; Turkish
// today) says so beside its Dictionary lookup choice (a0.8.7): by default it uses the new lookup where its word
// analyzer is installed, whether it is installed here, and on the computer the way to the analyzer's door where it is
// not; the person's choice still wins and is shown as chosen.  Driven on the real server (tests/glossjob_harness.py
// serve: its stores in a temporary tree), the computer's Settings -> Reading help at 1280 and the app's Settings ->
// Languages at 390, light and dark, in BOTH STATES: a server with no analyzer, and one with the analyzers of
// LOOKUP_DATA linked in (glossjob_harness serve --data: a folder holding analysis/, as lane core's cache does); with no
// LOOKUP_DATA the second state is said not driven.  Every other language's line is checked to say nothing of it.
//
//   LOOKUP_DATA=<a folder with analysis/> deno run --allow-all tests/lookup_rule_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOTS = Deno.env.get('SHOTS') || '';
let passed = 0, failed = 0;
const ok = (c, m) => { if (c) { passed++; console.log('ok   ' + m); } else { failed++; console.log('FAIL ' + m); } };

const probe = await new Deno.Command(PY, {args: ['-c', `
import json, sys
sys.path[:0] = ['lib']
import languages, resolve
rows = {c: resolve.default_rule(c) for c in languages.LANGS}
print(json.dumps({"rules": rows, "name": languages.LANGS["tr"].name}))`], stdout: 'piped', stderr: 'piped'}).output();
if (!probe.success) throw Error(td.decode(probe.stderr));
const P = JSON.parse(td.decode(probe.stdout).trim().split('\n').pop());
const NAME = P.name, DATA = Deno.env.get('LOOKUP_DATA') || '';
const RULED = Object.keys(P.rules).filter(c => P.rules[c] === 'with analyzer');
console.log(`"with analyzer" rows: ${RULED.join(', ')}`);
ok(RULED.includes('tr'), `${NAME}'s row is "with analyzer"`);
const errors = [];
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
const serve = async (data, app) => {
  const TMP = await Deno.makeTempDir({prefix: 'parseh-lookup-rule-'});
  const b = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
  if (!b.success) throw Error(td.decode(b.stderr));
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port), ...(app ? ['--app'] : []), ...(data ? ['--data', data] : [])],
                                    stdout: 'null', stderr: 'null'}).spawn();
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
  return {B, stop: async () => { hub.kill('SIGTERM'); await hub.status; await Deno.remove(TMP, {recursive: true}).catch(() => {}); }};
};
const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
  return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
const ratio = (a, b2) => { const x = lum(a), y = lum(b2); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
// the ink of an element on the first ground under it that is not transparent
const inkOf = (p, sel) => p.evaluate(s => {
  const e = document.querySelector(s); if (!e) return null;
  let g = e; let bg = 'rgba(0, 0, 0, 0)';
  while (g && /rgba\(0, 0, 0, 0\)|transparent/.test(bg)) { bg = getComputedStyle(g).backgroundColor; g = g.parentElement; }
  return {ink: getComputedStyle(e).color, bg: /rgba\(0, 0, 0, 0\)/.test(bg) ? 'rgb(255, 255, 255)' : bg};
}, sel);
const said = /It is installed on this (computer|device)\./;
const states = DATA ? [false, true] : [false];
if (!DATA) console.log('LOOKUP_DATA not given: the state with the analyzer installed is NOT driven');
try {
 for (const HAVE of states) {
  // the computer's page is a server's own; the app's is a server in the app mode (glossjob_harness --app)
  const {B, stop} = await serve(HAVE ? DATA : '', false);
  const app = await serve(HAVE ? DATA : '', true);
  const st = HAVE ? 'analyzer' : 'no analyzer';
  try {
  const lv = await (await fetch(app.B + '/m/settings/api/levels', {headers: {cookie: 'parseh_app_key=glossjob-test-key-0123456789abcdefghij'}})).json().catch(() => ({}));
  const trRow = ((lv.languages || []).filter(L => L.code === 'tr')[0] || {}).lookup_rule || {};
  ok(trRow.default === (HAVE ? 'new' : 'established'), `${st}: the server's default for ${NAME} is ${trRow.default} (${HAVE ? 'its analyzer linked in' : 'no analyzer'})`);
  for (const t of ['light', 'dark']) {
    // ---- THE COMPUTER'S SETTINGS -> READING HELP
    {
      const ctx = await br.newContext({viewport: {width: 1280, height: 900}, colorScheme: t, serviceWorkers: 'block'});
      await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
      const p = await ctx.newPage(); p.on('pageerror', e => errors.push(`computer ${st} ${t}: ` + e.message));
      await p.goto(B + '/settings/reading-help/');
      const open = p.locator('button[data-open="tr"]');
      if (await open.count().catch(() => 0) || await open.waitFor({timeout: 15000}).then(() => true, () => false)) await open.click();
      const line = p.locator('[data-lookup-rule="tr"]');
      const there = await line.waitFor({timeout: 30000}).then(() => true, () => false);
      ok(there, `computer ${st} ${t}: ${NAME}'s lookup choice has the rule's line` + (there ? '' : ' ' + JSON.stringify(await p.evaluate(() => ({
        open: [...document.querySelectorAll('[data-open]')].map(e => e.getAttribute('data-open')).join(','),
        lines: [...document.querySelectorAll('[data-lookup-line]')].map(e => e.getAttribute('data-lookup-line')).join(','),
        cards: [...document.querySelectorAll('[data-lang-card]')].map(e => e.getAttribute('data-lang-card')).join(',')})))));
      if (there) {
        const tx = (await line.innerText()).replace(/\s+/g, ' ');
        ok(new RegExp(`By default ${NAME} uses the new lookup where its word analyzer is installed\\.`).test(tx), `computer ${st} ${t}: it says the rule: ${tx}`);
        ok(HAVE ? said.test(tx) && !/Linguistic analysis/.test(tx) : /It is not installed on this computer/.test(tx), `computer ${st} ${t}: it says whether it is installed here (${HAVE ? 'it is' : 'it is not'})`);
        const a = line.locator('a[href="/settings/analysis/"]');
        ok(HAVE ? await a.count() === 0 : await a.count() === 1, `computer ${st} ${t}: ${HAVE ? 'no way to the door, it is here' : 'the way to Settings → Linguistic analysis'}`);
        ok(/wins either way/.test(tx), `computer ${st} ${t}: the person's choice still wins`);
        const sel = p.locator('select[data-lookup="tr"]');
        ok(await sel.inputValue() === (HAVE ? 'new' : 'established'), `computer ${st} ${t}: the choice shown is the default here (${await sel.inputValue()})`);
        const ink = await inkOf(p, '[data-lookup-rule="tr"]'), r = ratio(ink.ink, ink.bg);
        ok(r >= 4.5, `computer ${st} ${t}: the line is readable, ${r.toFixed(1)}:1`);
        if (!HAVE) { const li = await inkOf(p, '[data-lookup-rule="tr"] a'), lr = ratio(li.ink, li.bg); ok(lr >= 4.5, `computer ${st} ${t}: the link is readable, ${lr.toFixed(1)}:1`); }
        // the person's choice is shown as chosen, and the line stays
        const saved = p.waitForResponse(r2 => r2.url().endsWith('/__prefs') && r2.request().method() === 'POST');
        await sel.selectOption(HAVE ? 'established' : 'new'); await saved;
        await p.reload(); if (await p.locator('button[data-open="tr"]').waitFor({timeout: 15000}).then(() => true, () => false)) await p.locator('button[data-open="tr"]').click();
        await p.locator('select[data-lookup="tr"]').waitFor({timeout: 30000});
        ok(await p.locator('select[data-lookup="tr"]').inputValue() === (HAVE ? 'established' : 'new') && await p.locator('[data-lookup-rule="tr"]').count() === 1,
           `computer ${st} ${t}: a choice made is shown as chosen, the line still there`);
        if (SHOTS) await line.scrollIntoViewIfNeeded().then(() => p.screenshot({path: `${SHOTS}/lookup-rule-computer-${HAVE ? 'an' : 'na'}-${t}.png`}));
        // put it back
        const back = p.waitForResponse(r2 => r2.url().endsWith('/__prefs') && r2.request().method() === 'POST');
        await p.locator('select[data-lookup="tr"]').selectOption(HAVE ? 'new' : 'established'); await back;
        const others = await p.locator('[data-lookup-rule]').evaluateAll(es => es.map(e => e.getAttribute('data-lookup-rule')));
        ok(others.every(c => RULED.includes(c)), `computer ${st} ${t}: only "with analyzer" languages have the line (${others.join(',')})`);
      }
      await ctx.close();
    }
    // ---- THE APP'S SETTINGS -> LANGUAGES, at 390
    {
      const ctx = await br.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, colorScheme: t, serviceWorkers: 'block'});
      await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
      await ctx.addCookies([{name: 'parseh_app_key', value: 'glossjob-test-key-0123456789abcdefghij', url: app.B}]);
      const p = await ctx.newPage(); p.on('pageerror', e => errors.push(`app ${st} ${t}: ` + e.message));
      await p.goto(app.B + '/m/settings/languages/');
      const line = p.locator('[data-lookup-rule="tr"]');
      const there = await line.waitFor({timeout: 30000}).then(() => true, () => false);
      ok(there, `app ${st} ${t}: ${NAME}'s lookup choice has the rule's line`);
      if (there) {
        const tx = (await line.innerText()).replace(/\s+/g, ' ');
        ok(new RegExp(`By default ${NAME} uses the new lookup where its word analyzer is installed\\.`).test(tx), `app ${st} ${t}: it says the rule: ${tx}`);
        ok(HAVE ? said.test(tx) : /not in this version of the app/.test(tx), `app ${st} ${t}: it says whether it is here (${HAVE ? 'it is' : 'it is not'})`);
        const chosen = await p.locator(`[data-lookup-set^="tr:"][aria-checked="true"]`).getAttribute('data-lookup-set');
        ok(chosen === 'tr:' + (HAVE ? 'new' : 'established'), `app ${st} ${t}: the choice shown is the default here (${chosen})`);
        const ink = await inkOf(p, '[data-lookup-rule="tr"]'), r = ratio(ink.ink, ink.bg);
        ok(r >= 4.5, `app ${st} ${t}: the line is readable, ${r.toFixed(1)}:1`);
        const box = await line.boundingBox();
        ok(box && box.x >= 0 && box.x + box.width <= 390, `app ${st} ${t}: the line is inside the window (${box && Math.round(box.x)}–${box && Math.round(box.x + box.width)})`);
        if (SHOTS) await line.scrollIntoViewIfNeeded().then(() => p.screenshot({path: `${SHOTS}/lookup-rule-app-${HAVE ? 'an' : 'na'}-${t}.png`}));
      }
      await ctx.close();
    }
  }
  } finally { await stop(); await app.stop(); }
 }
  ok(!errors.length, 'no page errors' + (errors.length ? ': ' + errors.join(' | ') : ''));
} finally {
  await br.close();
}
console.log(`\nlookup_rule_pages (${DATA ? 'both states' : 'no analyzer only'}): ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
