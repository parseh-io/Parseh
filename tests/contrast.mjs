// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, sleep, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/contrast.mjs
//      CONTRAST_SHOTS=<dir> saves a screenshot of each page measured
//
// THE CONTRAST OF THE HOUSE HEADINGS AND OF THE "• correct answer" TAG (a0.8.0 UX review, finding 18), MEASURED FROM
// WHAT IS DRAWN: on the real hub over tests/words_harness.py's tree, at 1280x800, in the light, dark and sepia themes,
// every letter-spaced page heading (h1.idx, and .lang-head where a page has one) -- each run of its text, the
// language's own name and the link in it too -- against the background it is drawn on (the first opaque one up the
// tree), computed by the browser:
//   * a heading at least 3 : 1 (WCAG's large-text floor, which a 15-px letter-spaced capital needs as a minimum);
//   * the tag a wrong answer puts on the right option (sheet.css .answer-missed::after, .7em) at least 4.5 : 1,
//     reached by DRIVING the study page: a choice answered wrong until the tag is there.
// And nothing written under the checkout's config/.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('CONTRAST_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-contrast-'});
const td = new TextDecoder();
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const configBefore = (await run(PY, ['-c', OWN])).out;
// A TREE AND A HUB FOR EACH THEME, through the one launcher (tests/words_harness.py serve): each has the whole day's words
// before it.  The three answered their way through one day's, and which exercise a word gets is drawn at random: the
// last could come to the end of it with no choice to answer wrong (eleven exercises and not one, driven 12-29)
let hub = null, B = '';
async function fresh(theme) {
  if (hub) await hub.stop();
  const tree = `${TMP}/${theme}`;
  await Deno.mkdir(tree);
  const built = await run(PY, ['tests/words_harness.py', 'build', tree]);
  if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
  hub = await startServer({harness: 'tests/words_harness.py', args: ['serve', tree, '{port}'], ready: '/__activity', ms: 90000});
  B = hub.base;
}

/* what the browser draws: each text run's colour on the first opaque background above it, as a WCAG ratio */
const MEASURE = `(sel, pseudo) => {
  const rgb = s => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
    const v = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number); return {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1}; };
  const lum = c => { const f = x => { x /= 255; return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const bgOf = e => { for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor);
      if (c && c.a >= 0.99) return c; } return {r: 255, g: 255, b: 255, a: 1}; };
  const ratio = (f, b) => { const a = lum(f), c = lum(b); return (Math.max(a, c) + 0.05) / (Math.min(a, c) + 0.05); };
  const out = [];
  for (const h of document.querySelectorAll(sel)) {
    if (!h.getClientRects().length || getComputedStyle(h).visibility === 'hidden') continue;
    const runs = pseudo ? [[h, getComputedStyle(h, pseudo)]] :
      [h, ...h.querySelectorAll('*')].filter(e => [...e.childNodes].some(t => t.nodeType === 3 && t.textContent.trim()))
        .map(e => [e, getComputedStyle(e)]);
    for (const [e, cs] of runs) {
      const f = rgb(cs.color), b = bgOf(e);
      out.push({text: pseudo ? cs.content : (e.textContent || '').trim().slice(0, 30), fg: cs.color, bg: 'rgb(' + [b.r, b.g, b.b] + ')',
                ratio: Math.round(ratio(f, b) * 100) / 100, size: cs.fontSize});
    }
  }
  return out;
}`;

const THEMES = ['light', 'dark', 'sepia'];
// the pages with the house heading: the Words door's (the pair's name in it), a word's, the licences, Review later,
// the Settings pages a computer has, the analysis page
const PAGES = ['/words/?all', '/words/it-en/', '/words/fa-en/', '/words/it-en/word/cane', '/licences/', '/later/',
               '/settings/', '/settings/languages/', '/settings/reading/', '/settings/devices/'];
let browser;
try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  for (const theme of THEMES) {
    console.log(`the headings, ${theme}`);
    await fresh(theme);
    const ctx = await browser.newContext({viewport: {width: 1280, height: 800}, colorScheme: theme === 'dark' ? 'dark' : 'light'});
    await ctx.addCookies([{name: 'parseh_mode', value: 'browser', url: B}]);
    await ctx.addInitScript(() => { try { localStorage.setItem('parseh_mode', 'browser'); } catch (e) {} });
    const page = await ctx.newPage();
    // the theme as a person sets it (the one preference, lib/parseh.js Parseh.theme), which the toolbox keeps and
    // every page then wears -- a value put in localStorage by hand loses to the toolbox's newer one
    await page.goto(B + '/words/?all');
    await page.waitForFunction(() => window.Parseh && Parseh.theme, null, {timeout: 10000});
    await page.evaluate(t => Parseh.theme.set(t), theme);
    // ... and the toolbox has it (prefs.js tells it after a moment's grace): every page after this one wears it
    for (const t0 = Date.now();;) {
      const v = await fetch(B + '/__prefs').then(r => r.json()).catch(() => ({}));
      const got = v.settings && v.settings.parseh_theme;
      if ((got && typeof got === 'object' ? got.v : got) === theme) break;
      if (Date.now() - t0 > 15000) { check(false, `${theme}: the toolbox keeps the theme`, JSON.stringify(v.settings)); break; }
      await sleep(200);
    }
    const themed = () => page.evaluate(() => document.documentElement.getAttribute('data-theme') ||
                                             (document.body && document.body.getAttribute('data-theme')) || '');
    let seen = 0;
    for (const path of PAGES) {
      const r = await page.goto(B + path).catch(() => null);
      if (!r || r.status() >= 400) continue;           // a page this tree does not serve
      await page.waitForLoadState('networkidle', {timeout: 5000}).catch(() => {});
      const got = await page.evaluate(`(${MEASURE})('h1.idx, .lang-head', '')`);
      if (!got.length) continue;
      seen++;
      check((await themed()) === theme, `${theme} ${path}: the page wears the ${theme} theme`, await themed());
      if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/${theme}${path.replace(/[^\w]+/g, '-')}.png`}); }
      const low = got.filter(g => g.ratio < 3);
      check(!low.length, `${theme} ${path}: every run of the heading at least 3 : 1 (lowest ${Math.min(...got.map(g => g.ratio))} : 1)`,
            JSON.stringify(low));
    }
    check(seen >= 6, `${theme}: the headings were measured on ${seen} pages`);

    /* the tag: a choice answered wrong, on the study page */
    console.log(`the "correct answer" tag, ${theme}`);
    await page.goto(B + '/words/it-en/study');
    await page.waitForFunction(() => window.ParsehWords && ParsehWords.study, null, {timeout: 10000}).catch(() => {});
    check((await themed()) === theme, `${theme}: the study page wears the ${theme} theme`, await themed());
    /* a primary button under the pointer (a phone keeps :hover after the tap): its words on its own colour.  The
       dark theme's .btn:hover once outweighed .btn.primary:hover and drew pink words on the pink button (lane U1) */
    const hovered = async (ids, what) => {
      const id = await page.waitForFunction(l => l.find(i => { const e = document.getElementById(i);
        return e && e.getClientRects().length; }), ids, {timeout: 8000}).then(h => h.jsonValue(), () => null);
      if (!id) { check(false, `${theme}: ${what} is on the screen`); return; }
      const sel = '#' + id, b = page.locator(sel);
      await b.hover();
      await page.waitForTimeout(250);                  // the button's transition (.12 s) over
      const got = await page.evaluate(`(${MEASURE})('${sel}', '')`);
      check(got.length && got.every(g => g.ratio >= 4.5),
            `${theme}: ${what} under the pointer, its words at least 4.5 : 1 (${got.map(g => g.ratio + ' : 1, ' + g.fg + ' on ' + g.bg).join('; ')})`);
    };
    await page.waitForFunction(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current(), null, {timeout: 10000}).catch(() => {});
    await hovered(['btn-check', 'btn-show'], 'the primary button (Check or Show answer)');
    await page.mouse.move(0, 0);
    let tag = null, tried = 0, choices = 0, ended = 'all 25 looked at';
    for (let i = 0; i < 25 && !tag; i++) {
      const c = await page.waitForFunction(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current(), null, {timeout: 10000})
        .then(() => true, () => false);
      if (!c) { ended = 'no exercise came in 10 s'; break; }
      tried++;
      const s = await page.evaluate(() => ParsehWords.study.seq());
      const opts = page.locator('#study-stage .ex-option');
      if (await opts.count() > 1 && await opts.first().isVisible()) {
        choices++;
        // the last option: answered wrong whenever it is not the right one; the right one is then tagged
        await opts.last().click();
        if (await page.locator('#btn-check').isVisible()) await page.locator('#btn-check').click();
        await page.waitForFunction(() => !document.querySelector('#study-result').hidden, null, {timeout: 8000}).catch(() => {});
        const got = await page.evaluate(`(${MEASURE})('#study-stage .answer-missed', '::after')`);
        if (got.length) { tag = got; break; }
      }
      const next = page.locator('#btn-next:visible, #btn-skip:visible').first();
      if (!(await next.count())) { ended = 'no Next and no Skip'; break; }
      await next.click();
      await page.waitForFunction(n => ParsehWords.study.seq() > n, s, {timeout: 8000}).catch(() => {});
    }
    check(!!tag, `${theme}: a wrong choice put the tag on the right option`, tag ? '' : JSON.stringify({tried, choices, ended,
      says: await page.evaluate(() => (document.querySelector('#study-stage') || document.body).innerText.replace(/\s+/g, ' ').slice(0, 300))}));
    if (tag) await hovered(['btn-next'], 'Next');
    if (tag) {
      if (SHOTS) await page.screenshot({path: `${SHOTS}/${theme}-tag.png`});
      check(/correct answer/.test(tag[0].text) && tag.every(g => g.ratio >= 4.5),
            `${theme}: "• correct answer" at least 4.5 : 1 (${tag.map(g => g.ratio + ' : 1, ' + g.fg + ' on ' + g.bg).join('; ')})`);
    }
    await ctx.close();
  }
} finally {
  if (browser) await browser.close();
  if (hub) await hub.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
check((await run(PY, ['-c', OWN])).out === configBefore, "the checkout's config/ as it was");
done();
