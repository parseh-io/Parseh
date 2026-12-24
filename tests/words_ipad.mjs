// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS STUDY PAGE HELD SIDEWAYS, BESIDE A DECK'S (a0.8.3), driven in WebKit -- Safari's engine -- dressed as
   the owner's iPad mini installed as an app: 1133x744 CSS px held sideways, touch with five touch points, WebKit's
   Mac user agent (what Safari on an iPad sends), the Mobile pages chosen, and STANDALONE: navigator.standalone true
   and matchMedia('(display-mode: standalone)') matching, the two things the pages' own test reads (lib/parseh.js
   appStandalone; the study pages do not load parseh.js, so the suite reads them itself).  A CSS media query on display-mode cannot be forced in headless WebKit; the one rule that
   has one (lib/mobile.css, the hub's app door) is not on these pages.

   THE SAFE AREAS: headless WebKit has no env(safe-area-inset-*) to give, so they are set through the pages' own
   hook, --app-inset-top/right/bottom/left on <html> (lib/appbridge.js sets them in the app; every rule that keeps
   clear of a safe area takes max(env(), var(--app-inset-*))): an iPad mini held sideways in a home-screen app has
   24 px at the top (the status bar), 20 px at the foot (the home indicator) and none at the sides.  A phone held
   sideways (844x390, a notch's 47 px at the left and the gesture bar's 21 px at the foot) is driven too.

   WHAT THE OWNER SAW (2026-12-08): on Words' study page a white band down the right edge covered the exercise box,
   and a deck's study page on the same iPad did not.  The cause: held sideways the answer bar is a column down the
   right (markdown/app/static/mobile.css), and the page is given room for it only on body[data-page=study] and
   cram; Words' page (data-page=words-study) stayed centred at its width, and the column lay over its right edge.

   Each page, each size: nothing of the page sticks out past the viewport (no element's right edge past it, no
   sideways scroll), and the exercise box, the title and the counts are clear of the answer column.
   Run: PLAYWRIGHT_BROWSERS_PATH=<webkit> PARSEH_PYTHON=… deno run --allow-all tests/words_ipad.mjs
   WORDS_SHOTS=<dir> keeps a screenshot of each. */
import { webkit } from 'npm:playwright-core@1.52.0';
// WebKit absent from this computer (Playwright's browsers are fetched one by one): skipped whole and saying so,
// before anything is built or served.  Present but failing to launch stays a red, below.
{
  const wk = webkit.executablePath();
  let here = false;
  try { here = !!wk && Deno.statSync(wk).isFile; } catch (_) {}
  if (!here) {
    console.log(`SKIP: Playwright's WebKit is not installed on this computer (no ${wk || 'executable path'}; docs/releasing.md, "Before you start")`);
    Deno.exit(77);
  }
}

const root = new URL('..', import.meta.url).pathname;
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0;
const fails = [];
const check = (v, m) => { if (v) { passed++; console.log('  ok', m); } else { fails.push(m); console.log('  FAIL', m); } };
async function run(args) {
  const o = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(PY + ' ' + args.join(' ') + ': ' + td.decode(o.stderr));
  return td.decode(o.stdout);
}
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }

// the Words door's tree (tests/words_harness.py: an Italian-English practice pack), and a deck beside it
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-ipad-'});
await run(['tests/words_harness.py', 'build', TMP]);
const DECK = JSON.parse((await run(['-c', [
  'import sys, json', 'sys.path[:0] = ["lib", "markdown/app", "markdown/exlex", "tests"]', 'import decks',
  'decks.set_dir(sys.argv[1])', 'd = decks.create_deck("Everyday English", "en")',
  'decks.add_item(d["folder"], d["slug"], ":::exercise single-choice\\nprompt: Which article goes before [apple]{tl}?\\n' +
  '- [ ] [a]{tl}\\n- [x] [an]{tl}\\n- [ ] [the both]{tl}\\n:::")',
  'print(json.dumps({"folder": d["folder"], "slug": d["slug"]}))'].join('\n'), TMP + '/exercises'])).trim().split('\n').pop());
const port = freePort();
const log = [];
const hub = new Deno.Command(PY, {args: ['tests/words_harness.py', 'serve', TMP, String(port)], stdout: 'piped', stderr: 'piped'}).spawn();
for (const s of [hub.stdout, hub.stderr]) (async () => { for await (const c of s.pipeThrough(new TextDecoderStream())) log.push(c); })();
const B = `http://127.0.0.1:${port}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}

let browser;
try { browser = await webkit.launch(); }
catch (e) {
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status.catch(() => {});
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
  console.error('WebKit did not launch -- this suite needs Playwright\'s WebKit (docs/releasing.md, "Before you start"): ' + e.message);
  Deno.exit(2);
}

const FORMS = [
  {name: 'iPad mini sideways', w: 1133, h: 744, insets: {top: 24, right: 0, bottom: 20, left: 0}},
  {name: 'phone sideways', w: 844, h: 390, insets: {top: 0, right: 0, bottom: 21, left: 47}},
];
const PAGES = [['Words', '/words/it-en/study', 'words-study'],
               ['a deck', `/exercises/deck/${DECK.folder}/${DECK.slug}/study`, 'study']];

// what the page shows, measured as drawn: what sticks out past the viewport, and the boxes against the answer column
const measure = page => page.evaluate(() => {
  const iw = innerWidth, de = document.documentElement;
  const rect = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return r.width && r.height ? {l: r.left, t: r.top, r: r.right, b: r.bottom} : null; };
  const out = [];
  for (const e of document.querySelectorAll('body *')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height || getComputedStyle(e).visibility === 'hidden') continue;
    if (r.right > iw + 0.5 || r.left < -0.5)
      out.push(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
  }
  const bar = document.querySelector('.dk-answerbar');
  const fixed = bar && getComputedStyle(bar).position === 'fixed';
  return {iw, scroll: de.scrollWidth, client: de.clientWidth, out: out.slice(0, 8), fixed,
          bar: rect(bar), box: rect(document.querySelector('#study-stage')),
          title: rect(document.querySelector('.dk-title')), counts: rect(document.querySelector('#study-counts')),
          standalone: navigator.standalone === true && matchMedia('(display-mode: standalone)').matches, page: document.body.dataset.page,
          inset: getComputedStyle(de).getPropertyValue('--app-inset-bottom').trim()};
});
const clear = (a, bar) => !a || !bar || a.r <= bar.l + 0.5 || a.l >= bar.r - 0.5 || a.b <= bar.t + 0.5 || a.t >= bar.b - 0.5;

try {
  for (const f of FORMS) {
    const ctx = await browser.newContext({viewport: {width: f.w, height: f.h}, hasTouch: true, deviceScaleFactor: 2});
    await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: B}]);
    await ctx.addInitScript(insets => {
      try { Object.defineProperty(Navigator.prototype, 'maxTouchPoints', {get: () => 5}); } catch (e) {}
      try { Object.defineProperty(Navigator.prototype, 'standalone', {get: () => true, configurable: true}); } catch (e) {}
      try { Object.defineProperty(navigator, 'standalone', {get: () => true, configurable: true}); } catch (e) {}
      const mm = window.matchMedia.bind(window);
      window.matchMedia = q => /display-mode:\s*standalone/.test(q)
        ? {matches: true, media: q, onchange: null, addListener() {}, removeListener() {}, addEventListener() {},
           removeEventListener() {}, dispatchEvent() { return false; }}
        : mm(q);
      try { localStorage.setItem('parseh_mode', 'mobile'); } catch (e) {}
      // the safe areas, through the pages' own hook (lib/appbridge.js does the same in the app)
      // (WebKit runs this before <html> exists: set when it does)
      const set = () => { for (const [s, v] of Object.entries(insets)) document.documentElement.style.setProperty('--app-inset-' + s, v + 'px'); };
      if (document.documentElement) set();
      else new MutationObserver((_, o) => { if (document.documentElement) { o.disconnect(); set(); } })
        .observe(document, {childList: true});
    }, f.insets);
    console.log(`${f.name} (${f.w}x${f.h}, standalone, safe areas ${JSON.stringify(f.insets)})`);
    for (const [label, path, kind] of PAGES) {
      const page = await ctx.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(B + path);
      await page.waitForSelector('#study-stage .exercise', {timeout: 30000});
      await page.waitForFunction(() => { const b = document.querySelector('.dk-answerbar');
        return b && [...b.querySelectorAll('.btn')].some(x => x.offsetParent); }, null, {timeout: 15000});
      await sleep(400);
      const m = await measure(page);
      const at = `${label}, ${f.name}`;
      check(m.page === kind && m.standalone === true && m.inset === f.insets.bottom + 'px',
            `${at}: the page (${m.page}) believes it is an installed app, with the safe areas set` +
            ` (standalone ${m.standalone}, --app-inset-bottom ${JSON.stringify(m.inset)})`);
      check(m.scroll <= m.client && !m.out.length, `${at}: nothing sticks out past the viewport` +
            (m.out.length ? ' -- ' + m.out.join(', ') : '') + (m.scroll > m.client ? ` (scrolls sideways: ${m.scroll} > ${m.client})` : ''));
      check(m.fixed && m.bar && m.bar.l > m.iw / 2, `${at}: the answer bar is a column down the right edge`);
      check(clear(m.box, m.bar), `${at}: the exercise box is clear of the answer column` +
            (m.box && m.bar ? ` (box ends at ${Math.round(m.box.r)}, column begins at ${Math.round(m.bar.l)})` : ''));
      check(clear(m.title, m.bar) && clear(m.counts, m.bar), `${at}: the title and the counts are clear of it too`);
      check(!errors.length, `${at}: no error in the page` + (errors.length ? ': ' + errors.join(' / ') : ''));
      if (SHOTS) {
        await Deno.mkdir(SHOTS, {recursive: true});
        await page.screenshot({path: `${SHOTS}/${kind}-${f.w}x${f.h}.png`});
      }
      await page.close();
    }
    await ctx.close();
  }
} catch (e) {
  fails.push(String(e && e.stack || e));
  console.log('  FAIL', e);
} finally {
  await browser.close().catch(() => {});
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status.catch(() => {});
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\n${passed} passed, ${fails.length} failed`);
Deno.exit(fails.length ? 1 : 0);
