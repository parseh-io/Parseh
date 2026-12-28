// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP MODE'S FRAME (a0.7.1, lane 2B; docs/app.md "The bridge", docs/mobile.md "In the app mode"), driven through
   the launcher's harness (tests/lib/applaunch.mjs), headless, with the seeded tree, in the four forms:

     * the mode is fixed to mobile: a page told `parseh_mode=browser` (storage and cookie) still draws its mobile
       layout, and no Browser | Mobile switch is drawn in any bar or in the ⚙ sheet (no Interface group);
     * no install door, no service worker (one found is unregistered), no keep layer, no Anki;
     * THE LINK WALK: every link drawn on every mobile page (and in its ⚙ sheet) is followed as the WebView would
       open it; none may land on a browser layout -- a page that is not a mobile one, or the "not on this device"
       page -- other than the guide's;
     * no "the computer", "click", "hover", "browser interface", "press L" in what a page shows (its text, and the
       titles and labels lib/explain.js puts one tap away), with no partner and with one;
     * the server's gate: a browser page by address -> its mobile version, or "not on this device"; /m/install/,
       /m/kept/, /m/offline/ -> the hub; /sw.js and the manifest absent;
     * the bridge: back through ParsehPage reaches a pushed handler first; save() and an <a download> go through
       the bridge's stand-in into the run's downloads/.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_frame.mjs [--forms phone,tablet] [--no-partner]

   ITS WAITS (a0.8.7 tests rework, lane 2): no fixed pause.  A page opened is waited for until it is drawn -- loaded,
   its fonts in, its network quiet (capped: some pages ask the server every few seconds) and then its layout, its text
   and its links standing still (drawn(): what the walk reads is what the page has finished drawing); a sheet opened
   until it is in and at rest; a note's editor until it is there; a registration dropped, a download saved, until
   they are.  The checks are the toolbox's. */
import { startDevice } from './lib/applaunch.mjs';
import { check, done, until, onPage, still } from './lib/check.mjs';

const arg = (k, d) => { const i = Deno.args.indexOf(k); return i >= 0 ? Deno.args[i + 1] : d; };
const FORMS4 = (arg('--forms', '') || 'phone,phone-sideways,tablet,tablet-sideways').split(',');

/* A PAGE DRAWN: loaded, its fonts in, its network quiet (5 s at most: a page that asks the server every few seconds
   is never quiet), and then what the walk reads -- the window's scroll, the sheets, the text's length, the links --
   standing still for `quiet` ms */
function drawnNow() {
  const h = document.documentElement;
  return {y: Math.round(scrollY), url: location.pathname, cls: h.className, text: document.body ? document.body.innerText.length : -1,
    links: document.querySelectorAll('a[href]').length,
    sheets: [...document.querySelectorAll('.dk-sheet, .dk-scrim, .pg-panel')].map(x => x.className + Math.round(x.getBoundingClientRect().top)),
    moving: document.getAnimations().filter(a => a.playState === 'running' && Number.isFinite(a.effect.getComputedTiming().endTime)).length};
}
const rest = (page, what, quiet = 400) =>
  still(() => page.evaluate(drawnNow).catch(e => 'reading: ' + String(e).split('\n')[0]), what + ' at rest', {quiet, ms: 30000});
async function drawn(page, what) {
  await page.waitForLoadState('load').catch(() => {});
  await onPage(page, () => document.readyState === 'complete' && document.fonts.status === 'loaded', null, what + ' loaded, its fonts in', {ms: 20000}).catch(() => {});
  await page.waitForLoadState('networkidle', {timeout: 5000}).catch(() => {});
  await rest(page, what);
}

// the words a mobile page in the app mode never shows (decision 8, and "the far end named")
const BAD = /\b(the computer|on a computer|needs the computer|browser interface|click(?:ed|ing|s)?|hover(?:ing|s)?|mouse|press [A-Z])\b/i;
const ANKI = /\b(anki|\.?apkg)\b/i;

function pagesOf(S, more = {}) {
  const EN = S.decks.en, FA = S.decks.fa;
  const [docFa, docEn] = S.docs;
  const deck = `/exercises/deck/${EN.folder}/${EN.slug}/`;
  return ['/', '/m/books/', S.readers.fa, S.readers.en, '/m/videos/', `/youtube/v/${S.video}/`, '/exercises/',
    deck, `/exercises/deck/${EN.folder}/${EN.slug}/study`,
    `/exercises/deck/${FA.folder}/${FA.slug}/study`, '/studio/', `/studio/doc/${docFa.id}`,
    `/studio/doc/${docEn.id}`, '/later/', '/licences/',
    // the app mode's own pages (fix C): Settings and every section of it, the add flows, the editor, a note's edit,
    // the studio's prompt page, and the deck's options sheet
    '/m/settings/', ...(more.sections || []),
    '/m/books/add/', '/m/videos/add/', '/m/docs/add/', '/m/decks/add/',
    `/studio/doc/${docEn.id}/edit`, `/studio/doc/${docFa.id}/edit`, ...(more.note ? [more.note] : []), '/studio/prompt',
    {path: deck, name: deck + ' (its options sheet)', prep: deckOptions}];
}
const pathOf = e => typeof e === 'string' ? e : e.path;
const nameOf = e => typeof e === 'string' ? e : e.name;
async function deckOptions(page) {
  await page.evaluate(() => document.querySelector('#ad-deckmore').click());
  await page.waitForSelector('#ad-options', {timeout: 10000});
  await rest(page, 'the deck\'s More');
  await page.evaluate(() => document.querySelector('#ad-options').click());
  await page.waitForSelector('.dk-sheet.dk-in .ad-options', {timeout: 10000});
  await rest(page, 'the deck\'s options sheet');
}

/* WORDING OWED BY ANOTHER LANE: found by the walk, mended in a file this suite's lane does not own.  Each is said,
   and does not fail the walk, until that lane's work is merged; the source check below then holds the file to it
   (the line gone from the source = the entry to be dropped from this list). */
const OWED = [];
function owed(line) { return OWED.find(o => o.re.test(line)); }

/* A NOTE IN A BOOK'S SEAM, made as a person makes one (the reader's edit mode, a seam's +): its editor's address */
async function makeNote(d, page) {
  await page.goto(d.base + d.seeded.readers.en, {timeout: 60000});
  await page.waitForFunction(() => window.ParsehAppMedia && ParsehAppMedia.ready && document.querySelector('#am-edit'), null, {timeout: 30000});
  await page.evaluate(() => document.querySelector('#am-edit').click());
  await page.waitForFunction(() => document.querySelectorAll('.gap .plus').length > 2, null, {timeout: 20000});
  await page.evaluate(() => [...document.querySelectorAll('.gap .plus')][2].click());
  await page.waitForFunction(() => /\/notes\/doc\/[^/]+\/edit$/.test(location.pathname), null, {timeout: 30000});
  await drawn(page, 'the note\'s editor');
  return new URL(page.url()).pathname;
}
async function settingsSections(d, page) {
  await page.goto(d.base + '/m/settings/', {timeout: 60000});
  await onPage(page, () => [...document.querySelectorAll('a[href]')].some(a => /^\/m\/settings\/[a-z-]+\/$/.test(new URL(a.getAttribute('href'), location.href).pathname)),
               null, 'Settings drawing its sections', {ms: 20000}).catch(() => {});
  await drawn(page, 'Settings');
  return await page.evaluate(() => [...new Set([...document.querySelectorAll('a[href]')]
    .map(a => new URL(a.getAttribute('href'), location.href).pathname).filter(p => /^\/m\/settings\/[a-z-]+\/$/.test(p)))]);
}

/* What a page shows: the visible links (as the page would route them), the words in its text and in the titles,
   labels and placeholders of what is drawn, and the marks of the frame. */
async function look(page) {
  return await page.evaluate(() => {
    const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length) &&
                     getComputedStyle(e).visibility !== 'hidden';
    const links = [...document.querySelectorAll('a[href]')].filter(vis).map(a => {
      const h = a.getAttribute('href');
      let to = h;
      try { if (window.Parseh && Parseh.mode) to = Parseh.mode.route(h); } catch (_) {}
      return {text: (a.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40), href: new URL(to, location.href).href};
    });
    const said = [];
    for (const e of document.querySelectorAll('[title],[aria-label],[placeholder]')) {
      if (!vis(e)) continue;
      for (const k of ['title', 'aria-label', 'placeholder']) if (e.getAttribute(k)) said.push(e.getAttribute(k));
    }
    let regs = null;
    return {
      mode: document.documentElement.dataset.mode, app: document.documentElement.dataset.app,
      switches: [...document.querySelectorAll('[data-parseh-mode]')].filter(vis).length,
      install: [...document.querySelectorAll('.m-appdoor,[data-parseh-install],a[href^="/m/install"]')].filter(vis).length,
      keep: [...document.querySelectorAll('.kp-btn,.kp-pair,.kp-sheet,[class*="kp-chip"],.m-takeout,.m-giveback')]
        .filter(vis).map(e => e.className + ':' + e.textContent.trim().slice(0, 30)),
      // a page that loads the keep layer at all (lib/keep.js) has it in its app form; the studio's editor loads none
      keepApp: window.ParsehKeep ? !!window.ParsehKeep.app : true,
      interfaceRow: [...document.querySelectorAll('.pg-panel *, .pg-sheet *')].filter(vis)
        .some(e => /^\s*Interface\s*$/.test(e.textContent) || /Browser or mobile/i.test(e.textContent)),
      bridge: !!window.ParsehBridge && !!window.ParsehPage,
      text: document.body.innerText, said, links, regs, path: location.pathname,
    };
  });
}
async function workers(page) {
  return await page.evaluate(() => navigator.serviceWorker ? navigator.serviceWorker.getRegistrations().then(r => r.length) : -1);
}
async function openGear(page) {
  const g = page.locator('[data-parseh-gear]').filter({visible: true}).first();
  if (!(await g.count())) return false;
  try {
    await g.tap({timeout: 4000});
    // the ⚙ opened: the page's panel (html.pg-open) or the kit's sheet in
    await onPage(page, () => document.documentElement.classList.contains('pg-open') || !!document.querySelector('.dk-sheet.dk-in'), null,
                 'the ⚙ sheet open', {ms: 5000}).catch(() => {});
    await rest(page, 'the ⚙ sheet');
    return true;
  } catch (_) { return false; }
}
const owedSeen = new Map();
/* A TRUE LINE THE OWNER KEPT (2026-12-24): the Licences page's entry for the optional sentence model says where its
   files come from, and that model is fetched on a computer only (lib/notices.py, "The optional sentence model").
   Exempt: that one entry's text, on /licences/ only -- not the page, not the phrase anywhere else.  Its line must
   still be there, and no other line of the page may say "on a computer" (both checked where the walk reads it). */
const KEPT = [{page: '/licences/',
  line: /^In sentmodel\/models\/, when you ask for it under Sentence model, in Settings, on a computer: the model\u2019s files at one pinned revision, fetched from huggingface\.co\/sentence-transformers\/LaBSE\. /}];
function kept(r, line) { return KEPT.some(k => r.path === k.page && k.line.test(line.trim())); }
function keptProblems(r) {
  const out = [];
  for (const k of KEPT) if (r.path === k.page) {
    const lines = r.text.split('\n').map(l => l.trim());
    if (!lines.some(l => k.line.test(l))) out.push(`the kept line is gone from ${k.page}: drop it from KEPT`);
    const other = lines.filter(l => /\bon a computer\b/i.test(l) && !k.line.test(l));
    if (other.length) out.push(`another "on a computer" on ${k.page}: ` + other.map(l => l.slice(0, 100)).join(' | '));
    const twice = lines.filter(l => k.line.test(l) && (l.match(/\bon a computer\b/gi) || []).length > 1);
    if (twice.length) out.push(`the kept line says "on a computer" more than once on ${k.page}`);
  }
  return out;
}
function badLines(r) {
  const out = [];
  const take = (x, shown) => {
    const o = owed(x);
    if (o) { owedSeen.set(o.who, shown.slice(0, 140)); return; }
    out.push(shown.slice(0, 140));
  };
  for (const line of r.text.split('\n')) if ((BAD.test(line) && !kept(r, line)) || ANKI.test(line)) take(line, line.trim());
  for (const p of keptProblems(r)) out.push(p);
  for (const s of r.said) if (BAD.test(s) || ANKI.test(s)) take(s, '[title/label] ' + s);
  return [...new Set(out)];
}

/* A LINK'S TARGET, as the WebView opens it (Sec-Fetch-Dest: document): where it lands, and whether that is a
   browser layout.  A mobile page is one MOBILE_PAGES (lib/parseh.js) routes to itself, or a page of the mobile
   interface's own (/m/...), or the guide; a file (not text/html) is not a layout at all. */
async function landing(dev, page, url, mobilePaths) {
  const r = await page.request.get(url, {headers: {'Sec-Fetch-Dest': 'document'}, maxRedirects: 5, timeout: 30000});
  const type = r.headers()['content-type'] || '';
  const final = new URL(r.url());
  const body = type.includes('text/html') ? await r.text() : '';
  if (!type.includes('text/html')) return {ok: true, why: 'a file (' + type.split(';')[0] + ')', final: final.pathname};
  if (/data-app-absent/.test(body)) return {ok: false, why: '"not on this device"', final: final.pathname};
  if (/^\/guide(\/|$)/.test(final.pathname)) return {ok: true, why: 'the guide', final: final.pathname};
  if (r.status() >= 400) return {ok: false, why: 'HTTP ' + r.status(), final: final.pathname};
  const mobile = mobilePaths.some(rx => new RegExp(rx).test(final.pathname)) || /^\/m\/(books|videos)\//.test(final.pathname);
  return {ok: mobile, why: mobile ? 'a mobile page' : 'a browser layout', final: final.pathname};
}

const dev = await startDevice({tree: 'seeded', headless: true, limits: true, log: l => console.log('  · ' + l)});
const S = dev.seeded;
let PAGES = pagesOf(S);
try {
  {
    const page = await dev.newPage('phone');
    const sections = await settingsSections(dev, page);
    const note = await makeNote(dev, page);
    console.log(`  -- Settings' sections: ${sections.join(' ')}; a note made: ${note}`);
    check(sections.length >= 3, `Settings has its sections to walk (${sections.length})`);
    PAGES = pagesOf(S, {sections, note});

    console.log('\n== the studio\'s note page knows the app mode before its first paint');
    const bare = note.replace(/\/edit$/, '');
    const np = await dev.newPage('phone');
    await np.addInitScript(() => {
      window.__atBody = null;
      new MutationObserver((_, ob) => {
        if (!document.body || window.__atBody) return;
        const h = document.documentElement;
        window.__atBody = {app: h.getAttribute('data-app'), mode: h.getAttribute('data-mode'), form: h.getAttribute('data-form'),
                           kit: !!window.Devkit};
        ob.disconnect();
      }).observe(document, {childList: true, subtree: true});
    });
    await np.goto(dev.base + bare, {timeout: 60000});
    await onPage(np, () => window.__atBody !== null, null, 'the note page\'s <body> seen', {ms: 10000}).catch(() => {});
    const at = await np.evaluate(() => window.__atBody);
    check(at && at.app === 'android' && at.mode === 'mobile' && at.form === 'narrow' && at.kit,
           `${bare}: data-app, the mobile mode, data-form and the kit are on <html> before <body> is parsed (${JSON.stringify(at)})`);
    await np.context().close();
    await page.context().close();
  }
  // MOBILE_PAGES' own list, from the page: a path it routes to itself is a mobile page
  await dev.open('/');
  const mobilePaths = await dev.page.evaluate(() => Parseh.mode.pages
    .filter(p => typeof p.to === 'string' && !/^\/m\/kept/.test(p.to)).map(p => p.match.source));

  console.log('\n== the server\'s gate');
  const get = (path, dest = 'document') => dev.page.request.get(dev.base + path,
    {headers: dest ? {'Sec-Fetch-Dest': dest} : {}, maxRedirects: 0});
  for (const [p, to] of [['/m/install/', '/'], ['/m/kept/', '/'], ['/m/offline/', '/'], ['/books/', '/m/books/'],
                         ['/youtube/', '/m/videos/']]) {
    const r = await get(p);
    check(r.status() === 302 && r.headers()['location'] === to, `${p} opened in the app goes to ${to} (${r.status()} ${r.headers()['location'] || ''})`);
  }
  for (const p of ['/settings/', '/settings/devices/', `${S.unbuilt}/`]) {
    const r = await get(p);
    const b = await r.text();
    check(r.status() === 404 && /data-app-absent/.test(b) && /Not on this device/.test(b),
           `${p} opened in the app is the "not on this device" page (${r.status()})`);
  }
  const asFetch = await get('/settings/', 'empty');
  check(asFetch.status() === 200, '…but the same address fetched by a page (not opened as a page) is left alone');
  for (const p of ['/sw.js', '/manifest.webmanifest']) check((await get(p, '')).status() === 404, `${p} is absent in the app`);

  // the forms at once, each in a context of its own: a walk is nearly all waiting (a page drawn, its network quiet),
  // and one after the other the four took longer than a suite may
  await Promise.all(FORMS4.map(async form => {
    console.log(`\n== ${form}: every mobile page`);
    const page = await dev.newPage(form);
    // a page told the browser mode, both ways it can be told
    await page.context().addCookies([{name: 'parseh_mode', value: 'browser', url: dev.base}]);
    await page.addInitScript(() => { try { localStorage.setItem('parseh_mode', 'browser'); } catch (_) {} });
    const allLinks = new Map();
    for (const e of PAGES) {
      const p = pathOf(e);
      await page.goto(dev.base + p, {timeout: 60000});
      await drawn(page, nameOf(e));
      if (e.prep) await e.prep(page);
      let r = await look(page);
      const where = `${form} ${nameOf(e)}`;
      check(r.app === 'android' && r.mode === 'mobile', `${where}: data-app, and the mobile layout though parseh_mode says browser (${r.mode})`);
      check(r.switches === 0, `${where}: no Browser | Mobile switch drawn (${r.switches})`);
      check(r.install === 0, `${where}: no install door`);
      check(r.keep.length === 0 && r.keepApp, `${where}: no keep layer (${r.keep.join(', ')})`);
      check(r.bridge, `${where}: ParsehBridge and ParsehPage are there`);
      let bad = badLines(r);
      const links = [...r.links];
      if (!e.prep && await openGear(page)) {
        const g = await look(page);
        check(!g.interfaceRow && g.switches === 0, `${where}: its ⚙ sheet has no Interface group and no switch`);
        bad = [...new Set([...bad, ...badLines(g)])];
        links.push(...g.links);
      }
      check(bad.length === 0, `${where}: no computer, click, hover or Anki words` + (bad.length ? ':\n      ' + bad.join('\n      ') : ''));
      for (const l of links) {
        const u = new URL(l.href);
        if (u.origin !== new URL(dev.base).origin) continue;
        const key = u.pathname + u.search;
        if (!allLinks.has(key)) allLinks.set(key, `${p} «${l.text}»`);
      }
    }
    check(await workers(page) === 0, `${form}: no service worker registered after ${PAGES.length} pages`);
    console.log(`  -- ${form}: the link walk: ${allLinks.size} distinct targets`);
    // the links of every link-walked page that a step of a flow, or a section, draws later are in the walk above:
    // each flow and each section is opened at its own address
    const wrong = [];
    for (const [key, from] of allLinks) {
      const L = await landing(dev, page, dev.base + key, mobilePaths);
      if (!L.ok) wrong.push(`${key} -> ${L.final}: ${L.why}  (from ${from})`);
    }
    check(wrong.length === 0, `${form}: no link leads to a browser layout other than the guide` +
           (wrong.length ? ':\n      ' + wrong.join('\n      ') : ''));
    await page.context().close();
  }));

  console.log('\n== a worker found is unregistered');
  {
    // a WebView that once ran the web app may carry a registration; in the app mode its script is absent (/sw.js
    // 404 above), so one cannot be made here: the page is shown a registration it already has, and must drop it
    const page = await dev.newPage('phone');
    await page.addInitScript(() => {
      window.__unregistered = 0;
      const fake = {scope: location.origin + '/', unregister() { window.__unregistered++; return Promise.resolve(true); }};
      navigator.serviceWorker.getRegistrations = () => Promise.resolve([fake]);
    });
    await page.goto(dev.base + '/m/books/');
    await onPage(page, () => window.__unregistered >= 1, null, 'the registration dropped', {ms: 10000}).catch(() => {});
    const n = await page.evaluate(() => window.__unregistered);
    check(n >= 1, `a registration found when an app page opens is unregistered (${n})`);
    await page.context().close();
  }

  console.log('\n== the bridge: back, and save');
  {
    await dev.open('/exercises/');
    await dev.open('/later/');
    const took = await dev.page.evaluate(() => {
      window.__took = [];
      ParsehPage.pushBack(() => { window.__took.push('first'); return true; });
      ParsehPage.pushBack(() => { window.__took.push('passes'); return false; });
      return ParsehPage.backs();
    });
    const r1 = await dev.back();
    const t1 = await dev.page.evaluate(() => window.__took.slice());
    check(took === 2 && /took it/.test(r1) && JSON.stringify(t1) === '["passes","first"]',
           `back reaches the pushed handlers first, newest first, one passing it on (${r1}; ${t1})`);
    const left = await dev.page.evaluate(() => ParsehPage.backs());
    check(left === 1, `the handler that took it is taken off; the one that passed stays (${left})`);
    await dev.page.evaluate(() => ParsehPage.popBack());
    // a0.7.3: back is up, never history -- Review later's parent is the hub, not /exercises/ opened before it
    const r2 = await dev.back();
    await dev.page.waitForURL(u => new URL(u).pathname === '/', {timeout: 15000}).catch(() => {});
    await dev.page.waitForLoadState('load');
    check(/took it/.test(r2) && new URL(dev.page.url()).pathname === '/',
           `with nothing pushed back goes to the page's parent (the hub), not to the page before (${r2}, now ${new URL(dev.page.url()).pathname})`);
    // (what the shell does then -- the app to the background -- is the shell's; the launcher's stand-in goes back)
    const onHub = await dev.page.evaluate(() => ParsehPage.onBack());
    check(onHub === false, `on the hub back is the app's: the page answers false (${onHub})`);
    await dev.open('/');

    const before = dev.calls.length;
    const res = await dev.page.evaluate(() => ParsehBridge.save('frame-test.txt', 'text/plain', 'hello from 2B'));
    const saved = await Deno.readTextFile(dev.downloads + '/frame-test.txt').catch(() => '');
    check(res.how === 'app' && saved === 'hello from 2B' && dev.calls.slice(before).some(c => c.method === 'save'),
           `ParsehBridge.save goes through ParsehApp.save into downloads/ (${JSON.stringify(res)})`);
    await dev.page.evaluate(() => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob(['a blob a page made'], {type: 'text/plain'}));
      a.download = 'made-by-page.txt';
      document.body.appendChild(a);
      a.click();
    });
    let blob = '';
    await until(async () => (blob = await Deno.readTextFile(dev.downloads + '/made-by-page.txt').catch(() => '')), 'the page\'s download saved', {ms: 8000}).catch(() => {});
    check(blob === 'a blob a page made', 'an <a download> of a blob: is caught and saved through the bridge');
    const id = await dev.page.evaluate(() => [ParsehBridge.deviceId(), ParsehBridge.version()]);
    check(id[0] === dev.deviceId && id[1] === 'launcher', `deviceId() and version() are the app's (${id})`);
  }
} finally {
  await dev.close();
}

if (!Deno.args.includes('--no-partner')) {
  console.log('\n== with a paired computer: the far end named');
  const dp = await startDevice({tree: 'seeded', headless: true, limits: true, partner: true, log: () => {}});
  try {
    await dp.pair();
    const page = await dp.newPage('phone');
    await page.goto(dp.base + '/');
    const far = await page.evaluate(() => ParsehBridge.words.partner());
    check(far.length > 0, `the pages know the partner's name (${far})`);
    const sections2 = await settingsSections(dp, page);
    const note2 = await makeNote(dp, page);
    for (const e of pagesOf(dp.seeded, {sections: sections2, note: note2})) {
      const p = pathOf(e);
      await page.goto(dp.base + p, {timeout: 60000});
      await drawn(page, nameOf(e));
      if (e.prep) await e.prep(page);
      let r = await look(page);
      let bad = badLines(r);
      if (!e.prep && await openGear(page)) bad = [...new Set([...bad, ...badLines(await look(page))])];
      check(bad.length === 0, `with a partner, ${nameOf(e)}: no computer, click, hover or Anki words` + (bad.length ? ':\n      ' + bad.join('\n      ') : ''));
    }
    await page.goto(dp.base + '/m/books/');
    const note = await page.evaluate(() => (document.querySelector('.m-off .m-bnote') || {}).textContent || '');
    check(note.includes(far), `an unbuilt book names the partner: "${note}"`);
  } finally {
    await dp.close();
  }
}

console.log('\n== wording owed by another lane (expected to fail until that lane is merged)');
for (const o of OWED) {
  const src = await Deno.readTextFile(new URL('../' + o.file, import.meta.url)).catch(() => '');
  const there = o.re.test(src);
  console.log(`  ${there ? 'EXPECTED-FAIL (until merged)' : 'gone from the source: drop this entry'} ${o.who}` +
              (owedSeen.has(o.who) ? ` -- seen by the walk: ${owedSeen.get(o.who)}` : ' -- not reached by the walk'));
}
done();
