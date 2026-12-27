// SPDX-License-Identifier: GPL-3.0-or-later
// "INSTALL WHAT THIS PAIR NEEDS", DRAWN FROM THE ENGINE'S OWN ANSWER (a0.8.7, the coordinator's finding 1; lib/glossladder.py
// wanted, from glossquality.needs alone), on the computer's Settings -> Reading help at 1280 and 390, light and dark, each
// theme checked drawn.  A fresh tree (nothing installed), a fixture measure for Persian -> English on the joint line with
// the analyzer among its parts (the shipped lib/glossquality.json): the card says how the pair is glossed now (nothing: no dictionary) and how its measure was made, never by a "line"
// and the measure aimed at, never "Everything this pair needs is installed"; the analyzer is named with a link to its own
// page; the server translators the line is short of are said; the total before the button lists what the button
// installs, and the page's own translator is not among them.  Nothing is installed: "Not now" is pressed.
//     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/install_card_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOTS = Deno.env.get('SHOTS') || '';
let passed = 0, failed = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
const TMP = await Deno.makeTempDir({prefix: 'parseh-install-card-'});
const o = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!o.success) throw Error(td.decode(o.stderr));
// THE SHIPPED MEASURE (lib/glossquality.json, never a made-up row): the card must say fa-en's row exactly, in the
// engine's own words for it (glossquality.said, with the card's names for the parts)
const SHIPPED = await new Deno.Command(PY, {args: ['-c', `
import json, sys
sys.path[:0] = ['lib']
import glossquality, glossladder
r = [x for x in glossquality.rows() if x["pair"] == "fa-en" and x["default"]][0]
n = glossquality.needs("fa", "en", None, [])
t = n["translators"]
names = [glossladder._translator_said("fa", "en", x)[0] for x in t["fetch"]]
print(json.dumps({"said": glossquality.said(r, glossladder.NAMES), "row": r, "fetch": names, "want": t["want"], "reachable": t["reachable"]}))`], stdout: 'piped', stderr: 'piped'}).output();
if (!SHIPPED.success) throw Error(td.decode(SHIPPED.stderr));
const FA = JSON.parse(td.decode(SHIPPED.stdout).trim());
console.log('  the shipped fa-en row: ' + FA.said);
console.log(`  core's needs: ${FA.want} translators wanted, to fetch here by name: ${FA.fetch.join(', ') || 'none'} (reachable ${FA.reachable})`);
const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port)], stdout: 'null', stderr: 'null'}).spawn();
const B = `http://127.0.0.1:${port}`;
for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], posts = [];
try {
  for (const [w, h] of [[1280, 900], [390, 844]]) for (const t of ['light', 'dark']) {
    const tag = `computer ${w} ${t}`;
    const ctx = await br.newContext({viewport: {width: w, height: h}, colorScheme: t});
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(`${tag}: ${e.message}`));
    p.on('request', r => { if (r.method() === 'POST' && /\/(getdict|getcorpus|getmodel|getown|sentence-model\/get)$/.test(r.url())) posts.push(`${tag}: ${r.url()}`); });
    await p.goto(`${B}/settings/reading-help/`);
    await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
      if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
    await p.waitForFunction(x => document.documentElement.getAttribute('data-theme') === x, t, {timeout: 8000}).catch(() => {});
    const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
    const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
    ok(d[0] === t && (lum < 100) === (t === 'dark'), `${tag}: drawn ${t} (${d.join(', ')})`);
    const card = '[data-gl-pair="fa-en"]';
    const there = await p.waitForSelector(card, {timeout: 30000}).then(() => true, () => false);
    ok(there, `${tag}: the Persian → English card`);
    if (!there) { await ctx.close(); continue; }
    const txt = s => p.evaluate(x => { const e = document.querySelector(x); return e ? e.textContent.replace(/\s+/g, ' ').trim() : ''; }, s);
    ok(!(await p.$(card + ' [data-gl-complete]')) && !/Everything this pair needs is installed/.test(await txt(card)),
       `${tag}: never "Everything this pair needs is installed" on a fresh tree`);
    const runs = await txt(card + ' [data-gl-runs]');
    ok(await p.getAttribute(card + ' [data-gl-runs]', 'data-gl-runs') === 'none' && /^Nothing is installed for this pair yet: without a dictionary Parseh glosses nothing\./.test(runs) &&
       runs.includes('The quality measured with two translators reading the whole sentence: ' + FA.said) && FA.row.chunks === 450 && !/\b(old|new|joint) line\b/.test(await txt(card)),
       `${tag}: the line it runs and the measure aimed at: ${await txt(card + ' [data-gl-runs]')}`);
    const miss = await txt(card + ' [data-gl-missing]');
    const an = await p.getAttribute(card + ' [data-gl-missing] a', 'href').catch(() => null);
    // the translators to fetch are the button's, by name; only those no install gives here are said as missing
    ok((FA.reachable ? !/translator/.test(miss) : /the measure was made with \d translators that run on this computer, and only/.test(miss)) &&
       !/more translator|still to install/.test(miss) && /word analyzer/i.test(miss) && an === '/settings/analysis/',
       `${tag}: what else the measure needs, the analyzer with its own page: ${miss} (${an})`);
    const ratio = await p.evaluate(sel => {
      const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(x => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
                         return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
      const a = document.querySelector(sel); let g = a, bg = 'rgba(0, 0, 0, 0)';
      while (g && /rgba\(0, 0, 0, 0\)|transparent/.test(bg)) { bg = getComputedStyle(g).backgroundColor; g = g.parentElement; }
      if (/rgba\(0, 0, 0, 0\)/.test(bg)) bg = 'rgb(255, 255, 255)';
      const x = lum(getComputedStyle(a).color), y = lum(bg);
      return Math.round((Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) * 10) / 10;
    }, card + ' [data-gl-missing] a');
    ok(ratio >= 4.5, `${tag}: the analyzer's link reads on its ground (${ratio}:1)`);
    const second = await p.$$eval(card + ' .gl-step', l => l.map(e => e.textContent).find(x => /LaBSE/.test(x)) || '');
    ok(/Second sentence model/.test(second) && /after the dictionary/.test(second), `${tag}: the second sentence model is a step of its own: ${second}`);
    await p.click(card + ' [data-gl-all]');
    await p.waitForSelector(card + ' .gl-total');
    const total = await txt(card + ' .gl-total');
    // what the shipped row asks and Install gets: the dictionary first, the sentences people translated where the row has
    // them, the sentence model, and the server translators core's needs fetches, BY NAME in the same press; never the
    // page's translator (Mozilla), nor the analyzer (its own page)
    ok(/^This gets a dictionary/.test(total) && /the sentence model/.test(total) === FA.row.parts.includes('sentence') &&
       /sentences people translated/.test(total) === FA.row.parts.includes('corpus') && !/analyzer|Mozilla/.test(total) &&
       /the second sentence model \(LaBSE\) \(\d/.test(total) && FA.fetch.every(n => total.includes(n)),
       `${tag}: the total names what the button installs, the translators by name (${FA.fetch.join(', ')}), never the page's translator nor the analyzer: ${total}`);
    if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await p.locator(card).screenshot({path: `${SHOTS}/install-card-${w}-${t}.png`}); console.log(`  shot ${SHOTS}/install-card-${w}-${t}.png`); }
    await p.click(card + ' [data-gl-notnow]');
    ok(await p.isVisible(card + ' [data-gl-all]:not([data-gl-go])'), `${tag}: "Not now" puts the button back`);
    await ctx.close();
  }
  ok(!posts.length, 'nothing installed', posts.join(' | '));
  ok(!errs.length, 'no page error', errs.join(' | '));
} finally {
  await br.close();
  try { hub.kill('SIGTERM'); } catch (_e) {}
  await hub.status;
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\ninstall_card_pages: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
