// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TEXT KEEPS ITS PLACE UNDER A BAR WHOSE CONTROLS COME LATE (a0.8.8).  Every page that wears a bar -- PAGES below --
   is opened as a new browser opens it, with every script but the head's own held back until the page is drawn, and then let
   go: from the first frame to the last

     1. the first thing under the bar does not move, at any width, in the browser layout and the mobile one;
     2. and once the bar is whole there is no empty room: nothing holds it taller than its controls make it, no place kept
        for one of them is left, and the room under a fixed bar is the bar's own height (a book's reader keeps 6px of air more, lib/parseh.js).

   The app's forms: tests/app_bar_rooms.mjs.

   PAGES IS THE WHOLE LIST: the pages Parseh links to are followed from the hub, Settings' own index among them, and one
   that is not in PAGES is red until it is named there.  A book's reader, whose bar no page can know before it is told, has
   its cases in tests/where_pages.mjs and tests/gear_reader.mjs.

     CHROME_BIN=... PARSEH_PYTHON=... deno run --allow-all tests/bar_rooms.mjs
   BAR_ONLY=<regex on the page's name>, BAR_PART=browser|words: less of it.  BAR_TABLE=1 prints every page's px. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startServer } from './lib/server.mjs';
import { heads, measured, watch, wrong } from './lib/barrooms.mjs';
import { check, done, sleep } from './lib/check.mjs';

Deno.chdir(await Deno.realPath(new URL('..', import.meta.url)));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', PART = Deno.env.get('BAR_PART') || '', TABLE = !!Deno.env.get('BAR_TABLE');
const ONLY = new RegExp(Deno.env.get('BAR_ONLY') || '.');
const AT_ONCE = 5;

/* name, address as a pattern, and the address opened (made: what the harness built) */
const PAGES = [
  ['the hub', /^\/$/, () => '/'],
  ['Books', /^\/books\/$/, () => '/books/'],
  ['Add a book', /^\/books\/add\/$/, () => '/books/add/'],
  ['Videos', /^\/youtube\/$/, () => '/youtube/'],
  ['a channel', /^\/youtube\/c\/[^/]+\/$/, m => m.channel],
  ['the player', /^\/youtube\/v\/[^/]+\/$/, m => `/youtube/v/${m.video}/`],
  ['Add a video', /^\/youtube\/add\/$/, () => '/youtube/add/'],
  ['the studio library', /^\/studio\/$/, () => '/studio/'],
  ['the studio editor, a new page', /^\/studio\/new$/, () => '/studio/new'],
  ['the studio editor', /^\/studio\/doc\/[^/]+\/edit$/, m => `/studio/doc/${m.doc}/edit`],
  ['a studio document', /^\/studio\/doc\/[^/]+$/, m => `/studio/doc/${m.doc}`],
  ['the studio prompt', /^\/studio\/prompt$/, () => '/studio/prompt'],
  ['Exercises', /^\/exercises\/$/, () => '/exercises/'],
  ['a deck', /^\/exercises\/deck\/[^/]+\/[^/]+\/$/, m => m.deck + '/'],
  ['studying a deck', /^\/exercises\/deck\/[^/]+\/[^/]+\/study$/, m => m.deck + '/study'],
  ['cramming a deck', /^\/exercises\/deck\/[^/]+\/[^/]+\/cram$/, m => m.deck + '/cram'],
  ['Texts', /^\/texts\/$/, () => '/texts/'],
  ['Dictionary', /^\/dictionary\/$/, () => '/dictionary/'],
  ['Review later', /^\/later\/$/, () => '/later/'],
  ['the clip tray', /^\/clips\/$/, () => '/clips/'],
  ['Anki', /^\/anki\/sync\/$/, () => '/anki/sync/'],
  ['names', /^\/names\//, m => `/names/video/${m.video}/`],
  ['Licences', /^\/licences\/$/, () => '/licences/'],
  ['Parseh on a phone', /^\/m\/install\/$/, () => '/m/install/'],
  ['the phone\'s books', /^\/m\/books\/$/, () => '/m/books/'],
  ['the phone\'s videos', /^\/m\/videos\/$/, () => '/m/videos/'],
];
// on the Words tree: a pack, words studied
const WORDS = [
  ['Words', /^\/words\/$/, () => '/words/'],
  ['Words, a pair', /^\/words\/[a-z]+-[a-z]+\/$/, () => '/words/it-en/'],
  ['Words, the sentences', /^\/words\/[^/]+\/sentences\/?$/, () => '/words/it-en/sentences/'],
  ['Words, studying', /^\/words\/[^/]+\/study\/?$/, () => '/words/it-en/study'],
  ['Words, a word', /^\/words\/[^/]+\/word\/[^/]+$/, () => '/words/it-en/word/cane'],
  ['Dictionary, a language', /^\/dictionary\/[a-z]+\/$/, () => '/dictionary/it/'],
];
const widths = (list, extra) => list.map(width => ({width, ...extra}));
const CASES = [...widths([1920, 1440, 1280, 1000, 860, 780, 700, 640, 560, 520, 480, 430, 390, 360]),
  ...widths([1000, 430, 390, 360], {mobile: true}), ...widths([700, 390], {touch: true}),
  {width: 1280, zoom: 200}, {width: 700, zoom: 150}, {width: 1000, zoom: 70}, {width: 390, zoom: 150, mobile: true}];
const said = c => c.width + (c.mobile ? ' mobile' : '') + (c.touch ? ' touch' : '') + (c.zoom ? ` at ${c.zoom} %` : '');

const errors = [];
async function table(browser, base, pages, made) {
  for (const [name, , at] of pages) {
    if (!ONLY.test(name)) continue;
    const url = at(made), {ok, wait} = await heads(base, url);
    check(ok, `${name}: ${url} opens`);
    if (!ok) continue;
    const todo = [...CASES], bad = [], all = [];
    let drawn = 0;
    await Promise.all(Array.from({length: AT_ONCE}, async () => {
      for (let c; (c = todo.shift());) {
        const ctx = await browser.newContext({viewport: {width: c.width, height: 860}, ...(c.mobile || c.touch ? {isMobile: true, hasTouch: true} : {})});
        await ctx.route(u => u.hostname !== 'localhost' && u.hostname !== '127.0.0.1', r => r.abort());
        await ctx.addInitScript(([mobile, zoom]) => {
          if (mobile) { localStorage.setItem('parseh_mode', 'mobile'); document.cookie = 'parseh_mode=mobile; Path=/'; }
          if (zoom) localStorage.setItem('parseh_zoom', String(zoom));
        }, [!!c.mobile, c.zoom || 0]);
        await ctx.addInitScript(watch);
        const page = await ctx.newPage();
        page.on('pageerror', e => errors.push(`${name} ${said(c)}: ${e.message}`));
        const g = await measured(page, base, url, wait);
        await ctx.close();
        if (!g) { all.push(said(c) + ': no bar'); continue; }
        drawn++;
        all.push(`${said(c)}: ${g.moved} (${g.bar[1]})${g.early ? '' : ' (not held)'}`);
        if (wrong(g)) bad.push(said(c) + ': ' + wrong(g));
      }
    }));
    if (TABLE) console.log('  ==', name, '|', all.join('; '));
    check(drawn > 0, `${name}: its bar is drawn`);
    check(!bad.length, `${name}: what is under the bar keeps its place, and no empty room is left (${drawn} cases)`, bad.join(' | '));
  }
}
/* the pages Parseh links to, from the hub on: each is in PAGES */
async function everyPage(base, known, not) {
  const seen = new Set(), next = ['/', '/settings/'], unknown = [], settings = [];
  while (next.length && seen.size < 400) {
    const url = next.shift();
    if (seen.has(url)) continue;
    seen.add(url);
    const r = await fetch(base + url);
    if (!r.ok || !/text\/html/.test(r.headers.get('content-type') || '')) { await r.body?.cancel(); continue; }
    const html = await r.text(), at = new URL(r.url).pathname;
    if (/^\/settings\/./.test(at)) settings.push(at);
    else if (/class="(parseh-bar|topbar|m-topbar)|<header/.test(html) && !not.test(at) && at !== '/settings/' && !known.some(([, re]) => re.test(at))) unknown.push(at);
    if (/^\/names\//.test(at)) continue;
    for (const m of html.replace(/<script[\s\S]*?<\/script>/g, '').matchAll(/<a\b[^>]*\bhref="([^"#?]+)/g)) {
      const u = new URL(m[1].replace(/&amp;/g, '&'), base + at);
      if (u.origin === base && !/\/(guide|api|lib|download)\/|__|\.(zip|pdf|md|tex)$/.test(u.pathname) && !seen.has(u.pathname)) next.push(u.pathname);
    }
  }
  return {unknown: [...new Set(unknown)], settings: [...new Set(settings)].sort()};
}
async function built(harness) {
  let made = {};
  const srv = await startServer({harness, args: ['serve', '{tree}', '{port}'], ready: '/', build: async tree => {
    const o = await new Deno.Command(PY, {args: [harness, 'build', tree], stdout: 'piped', stderr: 'piped'}).output();
    if (!o.success) throw Error(new TextDecoder().decode(o.stderr));
    try { made = JSON.parse(new TextDecoder().decode(o.stdout).trim().split('\n').pop()); } catch (_) { /* it says nothing */ }
  }});
  return {srv, made};
}
async function stopped(srv) { const r = await srv.stop(); check(r.checkout === 'same', 'stopped, the checkout as it was: ' + (r.said || []).join('; ')); }

/* WHAT THE COMPUTER SAYS OF GLOSSING, ON A PHONE'S PLAYER (12-30: 360 px, 4 px; 320 px with a phrase flagged, 44):
   «gloss a stretch» joins the header where the computer can gloss the video, and the first frame is drawn before it has
   said so.  Whatever it says, or says nothing; then with a phrase flagged, whose own button joins the header too. */
async function asked(srv, made) {
  const url = `/youtube/v/${made.video}/`, {wait} = await heads(srv.base, url);
  const says = can => async r => { const a = await r.fetch(), j = await a.json(); j.installed.can = can; j.sends = false; await r.fulfill({json: j}); };
  const ANSWERS = {'can gloss': says(true), 'cannot gloss': says(false), 'no answer to be had': r => r.abort(), 'nothing yet': () => {}};
  const phone = async width => {
    const ctx = await browser.newContext({viewport: {width, height: 860}, isMobile: true, hasTouch: true});
    await ctx.route(u => u.hostname !== 'localhost' && u.hostname !== '127.0.0.1', r => r.abort());
    await ctx.addInitScript(() => { localStorage.setItem('parseh_mode', 'mobile'); document.cookie = 'parseh_mode=mobile; Path=/'; });
    return ctx;
  };
  for (const flagged of [false, true]) {
    if (flagged) {                                    // the computer keeps the flag for every browser after this one
      const ctx = await phone(390), page = await ctx.newPage();
      await page.goto(srv.base + url);
      check(await page.evaluate(async () => { const L = ParsehLater, ref = L.refOf(location.pathname);
        await L.add(L.record({kind: 'video', ref, lang: 'en', glossLang: 'en', title: 'A video', text: 'a', where: {start: 0, j: 0, text: 'a'}}));
        await L.sync();
        return L.count({ref}) === 1; }), 'a phrase of the video is flagged');
      await ctx.close();
    }
    const todo = [320, 330, 341, 345, 360, 374, 390, 480].flatMap(width => Object.keys(ANSWERS).map(what => ({width, what}))), bad = [], cases = todo.length;
    await Promise.all(Array.from({length: AT_ONCE}, async () => {
      for (let c; (c = todo.shift());) {
        const ctx = await phone(c.width);
        await ctx.addInitScript(watch);
        const page = await ctx.newPage();
        if (flagged) { await page.goto(srv.base + url); await page.waitForFunction(() => window.ParsehLater && ParsehLater.count({ref: ParsehLater.refOf(location.pathname)}) === 1); }
        await page.route(/glossjob\/state/, r => Promise.resolve(ANSWERS[c.what](r)).catch(() => {}));
        const g = await measured(page, srv.base, url, wait), say = g ? wrong(g) || (g.bar[1] > 62 ? `a second line, ${g.bar[1]}` : '') : 'no bar';
        if (say) bad.push(`${c.width}, ${c.what}: ${say}`);
        await ctx.close();
      }
    }));
    check(!bad.length, `the player on a phone${flagged ? ', a phrase flagged' : ''}: whatever the computer says of glossing, the video keeps its place under one line (${cases} openings)`, bad.join(' | '));
  }
  // a computer slow to answer: «checking…» comes after five seconds (on a line of its own the bar was 121 px and lay on the top of the video)
  for (const width of [320, 390]) {
    const ctx = await phone(width);
    await ctx.addInitScript(watch);
    const page = await ctx.newPage();
    await page.route(/__activity/, () => {});
    await page.goto(srv.base + url);
    const said = await page.waitForFunction(() => { const w = document.querySelector('header .kp-wait'); return !!w && w.getClientRects().length > 0; }, null, {timeout: 50000, polling: 100}).then(() => true, () => false);
    await sleep(1600);
    const g = await page.evaluate(() => { const S = __S.map(x => [x[0], x[1].playerwrap]).filter(x => x[1] != null), z = S.at(-1), e = document.querySelector('header .kp-wait'), w = e?.getBoundingClientRect();
      return {frames: S.length, moved: Math.max(...S.map(x => Math.abs(x[1] - z[1]))), bar: z[0], inside: !!w && w.left >= 0 && w.right <= innerWidth && w.width > 40, seen: !!w && document.elementFromPoint(w.left + w.width / 2, w.top + w.height / 2) === e}; });
    check(said && g.frames > 3 && g.moved <= 1 && g.bar <= 62 && g.inside && g.seen, `the player on a phone, ${width} px, the computer slow to answer: «checking…» is on the screen and the video keeps its place, the bar one line above it`, JSON.stringify({said, ...g}));
    await ctx.close();
  }
}

/* THE SAME OF A BOOK'S READER (12-30: a phrase flagged, 45 to 52 px at 360, 390 and 412; none flagged, 48 to 52 px of empty
   room at 345 and 375), the first opening and the second, which knows what the first came to; a phrase flagged on another
   device, which this one hears of once the book is open (under 360 px, 51 px); and a computer slow to answer, whose
   «checking…» comes after five seconds and goes (42 px). */
async function askedBook(srv) {
  const url = '/books/persian/mini-fa/reader/';
  const says = can => async r => { const a = await r.fetch(), j = await a.json(); j.installed.can = can; j.sends = false; await r.fulfill({json: j}); };
  const ANSWERS = {'can gloss': says(true), 'cannot gloss': says(false), 'no answer to be had': r => r.abort(), 'nothing yet': () => {}};
  const phone = async width => {
    const ctx = await browser.newContext({viewport: {width, height: 860}, isMobile: true, hasTouch: true, serviceWorkers: 'block'});
    await ctx.route(u => u.hostname !== 'localhost' && u.hostname !== '127.0.0.1', r => r.abort());
    await ctx.addInitScript(() => {
      localStorage.setItem('parseh_mode', 'mobile'); document.cookie = 'parseh_mode=mobile; Path=/';
      const S = window.__at = [];
      (function f() {
        const t = document.querySelector('.para .sub'), h = document.querySelector('header');      // its first sentence: a paragraph read no further than its tag has no words, and stands 16 px lower
        if (t && h) S.push([Math.round(t.getBoundingClientRect().top + scrollY), h.offsetHeight, performance.now()]);
        requestAnimationFrame(f);
      })();
    });
    return ctx;
  };
  // whole: the gear in, the answer had, and text and bar as they are for 1.3 s (a taller bar gets its room after one)
  const opened = async (page, own, flag) => {
    await page.goto(srv.base + url);
    await page.waitForFunction(([own, flag]) => {
      const S = window.__at || [], z = S.at(-1), root = document.documentElement;
      if (!z || !document.querySelector('header .pg-gear') || !window.ParsehLater || own && !root.classList.contains('m-gloss-own') || flag && !document.querySelector('header .later-btn:not([hidden])')) return false;
      let i = S.length - 1;
      while (i > 0 && S[i - 1][0] === z[0] && S[i - 1][1] === z[1]) i--;
      return z[2] - S[i][2] > 1300;
    }, [own, flag], {timeout: 50000, polling: 100});
    return page.evaluate(() => {
      const z = __at.at(-1), h = document.querySelector('header');
      return {moved: Math.max(...__at.map(x => Math.abs(x[0] - z[0]))), empty: parseFloat(getComputedStyle(document.body).paddingTop) - h.offsetHeight - 6, bar: h.offsetHeight,
              small: [...h.querySelectorAll('a,button')].filter(e => e.getClientRects().length && (e.offsetWidth < 44 || e.offsetHeight < 44)).length, past: h.scrollWidth > h.clientWidth};
    });
  };
  for (const flagged of ['', 'a phrase flagged', 'a phrase flagged on another device']) {
    if (flagged === 'a phrase flagged') {              // the computer keeps it for every browser after this one
      const ctx = await phone(430), page = await ctx.newPage();
      await opened(page);
      check(await page.evaluate(async () => { const L = ParsehLater, ref = L.refOf(location.pathname);
        await L.add(L.record({kind: 'book', ref, lang: 'fa', glossLang: 'en', title: 'A book', text: 'a', sub: '1.1-aaaaaaaaaaaa', k: 0, para: '1:1'}));
        await L.sync();
        return L.count({ref}) === 1; }), 'a phrase of the book is flagged');
      await ctx.close();
    }
    const heard = flagged === 'a phrase flagged', todo = [320, 345, 359, 360, 374, 375, 390, 400, 412, 430, 480].flatMap(width => Object.keys(ANSWERS).map(what => ({width, what}))), bad = [], cases = todo.length;
    await Promise.all(Array.from({length: AT_ONCE}, async () => {
      for (let c; (c = todo.shift());) {
        const ctx = await phone(c.width), page = await ctx.newPage();
        if (heard) {                                  // this device has heard of the flag, and learnt no height
          await opened(page);
          await page.waitForFunction(() => ParsehLater.count({ref: ParsehLater.refOf(location.pathname)}) === 1);
          await page.goto('about:blank');
          await page.goto(srv.base + '/licences/');
          await page.evaluate(() => localStorage.removeItem('bk_barroom'));
        }
        await page.route(/glossjob\/state/, r => Promise.resolve(ANSWERS[c.what](r)).catch(() => {}));
        for (const time of ['first', 'second']) {
          const g = await opened(page, c.what === 'can gloss', !!flagged);
          if (g.moved > 1 || Math.abs(g.empty) > 1 || g.bar > 62 || g.small || g.past) bad.push(`${c.width}, ${c.what}, the ${time} time: ${JSON.stringify(g)}`);
        }
        await ctx.close();
      }
    }));
    check(!bad.length, `a book on a phone${flagged && ', ' + flagged}: whatever the computer says of glossing, the text keeps its place and no empty room is left, the first time and the second (${cases} cases)`, bad.join(' | '));
  }
  for (const width of [320, 390]) {
    const ctx = await phone(width), page = await ctx.newPage();
    await page.route(/__activity/, () => {});
    await page.goto(srv.base + url);
    const said = await page.waitForFunction(() => { const w = document.querySelector('header .kp-wait'); return !!w && w.getClientRects().length > 0; }, null, {timeout: 50000, polling: 100}).then(() => true, () => false);
    await sleep(1600);                                // a bar taller for a second gets its room
    const g = await page.evaluate(() => { const S = __at, w = document.querySelector('header .kp-wait')?.getBoundingClientRect();
      return {moved: Math.max(...S.map(x => Math.abs(x[0] - S.at(-1)[0]))), bar: S.at(-1)[1], inside: !!w && w.left >= 0 && w.right <= innerWidth && w.width > 40}; });
    check(said && g.moved <= 1 && g.bar <= 62 && g.inside, `a book on a phone, ${width} px, the computer slow to answer: «checking…» is on the screen and the text keeps its place`, JSON.stringify({said, ...g}));
    await ctx.close();
  }
}

/* A PAGE WITHOUT THE "?" AND THE GUIDE LINK IS A PAGE: their scripts are written into the head, so a copy a device has not
   got, asked of a computer that says nothing, held a kept page blank for half a minute (lib/sw.js EXTRAS). */
async function without(srv) {
  const two = ['/lib/explain.js', '/lib/guidelink.js'], phone = {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true};
  const url = '/books/persian/mini-fa/reader/', text = p => p.waitForFunction(() => { const t = document.querySelector('.para'); return t && t.getClientRects().length > 0; }, null, {timeout: 50000, polling: 100});
  const ctx = await browser.newContext(phone), p = await ctx.newPage();
  await p.goto(srv.base + url);
  await p.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
  await p.reload();
  await p.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await p.reload();
  await p.waitForFunction(() => navigator.serviceWorker.controller && document.querySelector('header .pg-gear'), null, {timeout: 30000});
  const kept = await p.evaluate(async two => {
    const c = await caches.open('parseh-kept-suite'), of = performance.getEntriesByType('resource').map(e => new URL(e.name)).filter(u => u.origin === location.origin && /\.(js|css|otf|ttf|woff2?|json)$/.test(u.pathname)).map(u => u.pathname + u.search);
    for (const u of new Set([location.pathname, ...of])) await c.add(u).catch(() => {});
    for (const k of await caches.keys()) for (const u of two) await (await caches.open(k)).delete(u, {ignoreVary: true});
    return (await c.keys()).length;
  }, two);
  srv.pause();
  const t = Date.now();
  await p.goto(srv.base + url, {waitUntil: 'commit'}).then(() => text(p)).catch(() => {});
  const took = Date.now() - t;
  srv.resume();
  check(kept > 20 && took < 5000, `a kept book whose device lacks those two scripts, the computer silent: the text is there in ${took} ms`);
  await ctx.close();
  const q = await (await browser.newContext(phone)).newPage();
  await q.route(u => two.includes(u.pathname) && !u.search, r => r.abort());
  await q.goto(srv.base + url);
  await q.waitForFunction(() => document.querySelector('header .px-guide') && document.querySelector('header .px-ask'), null, {timeout: 15000}).catch(() => {});
  check(await q.evaluate(() => !!document.querySelector('header .px-guide') && !!document.querySelector('header .px-ask')), 'the two scripts refused the first time: asked for again, the guide link and the "?" come after all');
  await q.context().close();
}

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
try {
  if (!PART || PART === 'browser') {
    const {srv, made} = await built('tests/mobile_harness.py');
    const post = async (route, body) => await (await fetch(srv.base + route, {method: 'POST', headers: {'Content-Type': 'application/json', Origin: srv.base}, body: JSON.stringify(body)})).json();
    const doc = await post('/studio/api/docs', {markdown: '---\ntitle: A page\nlanguage: english\n---\n\n# A page\n\nA line.\n'});
    made.doc = doc.id || doc.meta.id;
    made.deck = `/exercises/deck/${made.decks.en.folder}/${made.decks.en.slug}`;
    made.channel = ((await (await fetch(srv.base + '/youtube/')).text()).match(/href="(\/youtube\/c\/[^"]+)"/) || [])[1];
    const {unknown, settings} = await everyPage(srv.base, [...PAGES, ...WORDS], /\/reader\/|^\/(studio\/note|lookup)\//);
    check(!unknown.length, 'every page with a bar that Parseh links to is in the list of this suite', unknown.join(' '));
    check(settings.length >= 10, `Settings' own index names its pages: ${settings.join(' ')}`);
    await table(browser, srv.base, [...PAGES, ['Settings', null, () => '/settings/'], ...settings.map(u => ['Settings, ' + u.split('/').slice(2, -1).join(' '), null, () => u])], made);
    if (ONLY.test('the player')) await asked(srv, made);
    if (ONLY.test('a book on a phone')) await askedBook(srv);
    await without(srv);
    await stopped(srv);
  }
  if (!PART || PART === 'words') {
    const {srv, made} = await built('tests/words_harness.py');
    await table(browser, srv.base, WORDS, made);
    await stopped(srv);
  }
  check(!errors.length, 'no page error: ' + errors.slice(0, 5).join('; '));
} finally { await browser.close().catch(() => {}); }
done();
