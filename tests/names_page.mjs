// SPDX-License-Identifier: GPL-3.0-or-later
// tests/names_page.mjs -- a book's list of names, its page (a0.8.7; lib/namespage.py, lib/names.js, lib/booknames.py;
// the owner 2026-12-26: "Do also create the page for the list of names").  Driven on the real server
// (tests/glossjob_harness.py: every store in a temporary tree; --fake: the seam's stand-in writes made-up glosses, no
// model) with tests/fixtures/books/persian/names-fa, a few sentences written for these tests (سارا in three passages,
// two of them glossed).  On the computer at 1280 and in the app at 390 (glossjob_harness --app), light and dark:
//   the door from the reader (the header's «names»; in the app the gear's row «Names»), the empty list and what it
//   says, adding a name with its spelling, the sentence of what happens to glosses already made with its TRUE count
//   (the passages that hold the word and are glossed, read from the book here), correcting the spelling, "Not a
//   name" and "Put it back as a name", the first place's link going to that chunk of the reader, and on the
//   computer "Gloss those passages again": its time said first, the job, its "Replace N glosses", done, and the
//   book's text changed in those passages alone.  In the app the page says where glossing again is done instead.
//   Contrast of the page's words and buttons; everything inside the window at 390.
//
//   SHOTS=<dir> deno run --allow-all tests/names_page.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOTS = Deno.env.get('SHOTS') || '';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const SARA = 'سارا';
let passed = 0, failed = 0;
const ok = (c, m) => { if (c) { passed++; console.log('ok   ' + m); } else { failed++; console.log('FAIL ' + m); } };
const errors = [];

const serve = async app => {
  const TMP = await Deno.makeTempDir({prefix: 'parseh-names-page-'});
  const b = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP, '--book', 'tests/fixtures/books/persian/names-fa'],
                                        stdout: 'piped', stderr: 'piped'}).output();
  if (!b.success) throw Error(td.decode(b.stderr));
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port), app ? '--fake=0.05' : '--fake=2', ...(app ? ['--app'] : [])],
                                    stdout: 'null', stderr: 'null'}).spawn();
  const B = `http://127.0.0.1:${port}`;
  let up = false;
  for (let i = 0; i < 300 && !up; i++) { try { await (await fetch(B + '/')).text(); up = true; } catch (_e) { await sleep(300); } }
  if (!up) throw Error('the server did not come up');
  return {B, TMP, stop: async () => { hub.kill('SIGTERM'); await hub.status; await Deno.remove(TMP, {recursive: true}).catch(() => {}); }};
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
const contrast = async (p, tag, sels) => {
  for (const s of sels) {
    const c = await inkOf(p, s);
    if (!c) { ok(false, `${tag}: ${s} is there for its contrast`); continue; }
    const r = ratio(c.ink, c.bg);
    ok(r >= 4.5, `${tag}: ${s} readable, ${r.toFixed(1)}:1`);
  }
};
const text = async (p, sel) => ((await p.locator(sel).first().innerText().catch(() => '')) || '').replace(/\s+/g, ' ').trim();
const shot = async (p, name) => { if (SHOTS) await p.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true}); };
const tex = async TMP => await Deno.readTextFile(`${TMP}/root/books/persian/names-fa/ch1.tex`);
// what the book itself says: the passages that hold the word and are glossed (a passage glossed = a chunk with a meaning)
const trueCount = async TMP => {
  const out = await new Deno.Command(PY, {args: ['-c', `
import json, sys
sys.path[:0] = ['lib', 'youtube/lib']
import booknames
ps, _ = booknames._passages("book", sys.argv[1])
print(json.dumps(sum(1 for p in ps if p["glossed"] and sys.argv[2] in p["text"])))`, `${TMP}/root/books/persian/names-fa`, SARA],
                                          stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(td.decode(out.stderr));
  return JSON.parse(td.decode(out.stdout).trim());
};

// the app's Back with nothing open, as the app asks for it (ParsehPage.onBack, lib/appbridge.js): up, to `want`
const backGoes = async (p, want, m) => {
  const took = await p.evaluate(() => window.ParsehPage.onBack());
  const there = await p.waitForURL(u => !u.pathname.startsWith('/names/'), {timeout: 15000}).then(() => true, () => false);
  ok(took === true && there && new URL(p.url()).pathname === want, `${m} (${new URL(p.url()).pathname})`);
};

const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
try {
  for (const APP of [false, true]) {
    const form = APP ? 'app 390' : 'computer 1280';
    for (const t of ['light', 'dark']) {
      const S = await serve(APP);   // a fresh tree each time: the list starts empty
      const tag = `${form} ${t}`;
      try {
        const ctx = await br.newContext(APP ? {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, colorScheme: t, serviceWorkers: 'block'}
                                            : {viewport: {width: 1280, height: 900}, colorScheme: t, serviceWorkers: 'block'});
        await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
        if (APP) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: S.B}]);
        // the page's own theme follows the person's choice: set it as the theme switch would
        await ctx.addInitScript(th => { try { localStorage.setItem('parseh_theme', th); } catch (e) {} }, t);
        const p = await ctx.newPage();
        p.on('pageerror', e => errors.push(`${tag}: ` + e.message));
        const NAMES = S.B + '/names/book/persian/names-fa/';

        // ---- THE DOOR, from the reader
        await p.goto(S.B + '/books/persian/names-fa/reader/');
        if (!APP) {
          const door = p.locator('#nmdoor');
          const there = await door.waitFor({timeout: 30000}).then(() => true, () => false);
          ok(there && await door.getAttribute('href') === '/names/book/persian/names-fa/', `${tag}: the reader's header has «names», to this book's list`);
          if (there) ok(await door.isVisible(), `${tag}: «names» is seen in the header`);
        } else {
          // the app's ⚙ (data-parseh-gear): its index, the first theme (Levels & reading), the row «Names»
          const tap = async sel => {
            await p.evaluate(s => document.querySelector(s).scrollIntoView({block: 'center'}), sel);
            const r = await p.evaluate(s => { const b = document.querySelector(s).getBoundingClientRect(); return {x: b.x + b.width / 2, y: b.y + b.height / 2}; }, sel);
            await p.touchscreen.tap(r.x, r.y);
          };
          const g = await p.waitForFunction(() => !!(window.ParsehGear && ParsehGear.mounted() && document.querySelector('[data-parseh-gear]')), null, {timeout: 30000}).then(() => true, () => false);
          ok(g, `${tag}: the reader has its ⚙`);
          if (g) {
            await tap('[data-parseh-gear]');
            const idx = await p.waitForFunction(() => !!document.querySelector('.pg-panel .pg-irow[data-pg-index=levels]'), null, {timeout: 10000}).then(() => true, () => false);
            const sum = idx ? await p.evaluate(() => document.querySelector('.pg-irow[data-pg-index=levels]').textContent.replace(/\s+/g, ' ')) : '';
            ok(idx && !/object Object/.test(sum) && /Levels & reading/.test(sum), `${tag}: the theme taking the row in keeps its own summary (${sum})`);
            if (idx) await tap('.pg-irow[data-pg-index=levels]');
            const seen = await p.waitForFunction(() => { const b = [...document.querySelectorAll('.pg-panel [data-pg-row=names] button')].find(x => x.getClientRects().length);
              if (!b) return false; b.setAttribute('data-test-names', '1'); return true; }, null, {timeout: 10000}).then(() => true, () => false);
            ok(seen, `${tag}: the ⚙'s first theme has the row «Names»`);
            await sleep(800);   // the sheet's slide, ended
            await shot(p, `names-door-app-gear-${t}`);
            if (seen) {
              await Promise.all([p.waitForURL(u => String(u).includes('/names/book/'), {timeout: 15000}).catch(() => {}), tap('[data-test-names]')]);
              ok(p.url() === NAMES, `${tag}: its row opens this book's list in the app's own page (${p.url()})`);
            }
          }
        }

        // ---- THE EMPTY LIST
        await p.goto(NAMES);
        const empty = p.locator('#nm-empty');
        ok(await empty.waitFor({timeout: 20000}).then(() => true, () => false), `${tag}: an empty list says it is empty`);
        ok(/Parseh keeps here the names it meets while glossing this book/.test(await text(p, '#nm-empty')), `${tag}: and when it fills: ${await text(p, '#nm-empty')}`);
        ok(await p.evaluate(() => document.documentElement.getAttribute('data-theme') || ''), `${tag}: the theme is set (${await p.evaluate(() => document.documentElement.getAttribute('data-theme'))})`);
        await contrast(p, tag + ' empty', ['.nm-intro', '#nm-empty', '.nm-backlink', '#nm-add button.nm-go', '#nm-add label']);
        await shot(p, `names-empty-${APP ? 'app' : 'computer'}-${t}`);

        // ---- the app's BACK is up: to the book, not the hub
        if (APP) {
          await backGoes(p, '/books/persian/names-fa/reader/', `${tag}: the app's Back goes to the book`);
          await p.goto(NAMES);
          await empty.waitFor({timeout: 20000});
        }

        // ---- ADD A NAME, with how a gloss shows it
        await p.fill('#nm-add-name', SARA);
        await p.fill('#nm-add-shown', 'Sara');
        await p.click('#nm-add button[type=submit]');
        const row = p.locator(`.nm-row[data-name="${SARA}"]`).first();
        ok(await row.waitFor({timeout: 15000}).then(() => true, () => false), `${tag}: the name added is on the list`);
        const want = await trueCount(S.TMP);
        const said = await text(p, '#nm-notice');
        ok(/is now a name of this book/.test(said), `${tag}: the page says what the change does: ${said}`);
        ok(await p.inputValue('#nm-add-name') === '' && await p.inputValue('#nm-add-shown') === '', `${tag}: the form is empty again once its name is on the list`);
        ok(new RegExp(`${want} glossed passages? holds? this word`).test(said) && want === 2,
           `${tag}: it says how many glossed passages hold the word, the book's own count (${want})`);
        ok(/kept as they are/.test(said) && /Nothing is rewritten unless you ask/.test(said), `${tag}: nothing is rewritten silently`);
        const rt = await text(p, `.nm-row[data-name="${SARA}"]`);
        ok(/In a gloss: Sara/.test(rt) && /Met in 3 passages; 2 of them are glossed\./.test(rt), `${tag}: the row: ${rt}`);
        const first = row.locator('a.nm-at');
        ok(await first.getAttribute('href') === '/books/persian/names-fa/reader/#parseh-chunk-0', `${tag}: where it was first met links into the reader (${await first.getAttribute('href')})`);
        ok(await first.innerText() === 'passage 1.1', `${tag}: the passage's number as the reader prints it beside the passage (${await first.innerText()})`);
        if (APP) {
          ok(await p.locator('#nm-again').count() === 0 && /This device glosses nothing itself/.test(said) && /gloss a stretch/.test(said),
             `${tag}: the app says where glossing again is done, and offers no button that cannot work here`);
        } else {
          ok(await p.locator('#nm-again').innerText() === 'Gloss those 2 passages again', `${tag}: "Gloss those 2 passages again" is its own button`);
        }
        await contrast(p, tag + ' list', ['.nm-said', '.nm-kept', '.nm-met', '.nm-sp', `.nm-row .nm-off`, '.nm-at']);
        if (APP) {
          const outside = await p.evaluate(() => [...document.querySelectorAll('#nm *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < -1 || r.right > innerWidth + 1); }).map(e => e.className || e.tagName).slice(0, 5));
          ok(!outside.length, `${tag}: everything is inside the window (${outside.join(',')})`);
        }
        await shot(p, `names-added-${APP ? 'app' : 'computer'}-${t}`);

        // ---- CORRECT HOW IT IS SHOWN
        await row.locator('.nm-correct').click();
        await row.locator('.nm-edit input').fill('Sarah');
        await row.locator('.nm-edit button[type=submit]').click();
        await p.waitForFunction(n => /In a gloss: Sarah/.test((document.querySelector(`.nm-row[data-name="${n}"]`) || {}).innerText || ''), SARA, {timeout: 15000}).catch(() => {});
        ok(/In a gloss: Sarah \(yours\)/.test(await text(p, `.nm-row[data-name="${SARA}"]`)), `${tag}: the spelling corrected is shown, as the person's`);
        ok(/is shown as “Sarah” from the next glossing/.test(await text(p, '#nm-notice')), `${tag}: and the page says when it counts: ${await text(p, '#nm-notice .nm-said')}`);

        // ---- GLOSS THOSE PASSAGES AGAIN (the computer)
        if (!APP) {
          const before = await tex(S.TMP);
          await p.click('#nm-again');
          const est = p.locator('#nm-est');
          ok(await est.waitFor({timeout: 30000}).then(() => true, () => false) && /for 2 sentences on this computer/.test(await est.innerText()),
             `${tag}: its time is said first: ${await text(p, '#nm-est')}`);
          ok(await tex(S.TMP) === before, `${tag}: nothing written by saying the time`);
          await shot(p, `names-again-time-${t}`);
          await p.click('#nm-start');
          // STOP, pressed while it glosses: the job stops, the page says what was replaced (nothing: a re-gloss
          // writes only on "Replace N glosses"), and Go on goes on from there
          const stop = p.locator('#nm-stop');
          ok(await stop.waitFor({timeout: 30000}).then(() => true, () => false), `${tag}: the running job has Stop: ${await text(p, '#nm-job-line')}`);
          await stop.click();
          const stopped = await p.locator('#nm-goon').waitFor({timeout: 60000}).then(() => true, () => false);
          ok(stopped, `${tag}: Stop stops it, with Go on: ${await text(p, '#nm-job')}`);
          ok(/^Nothing was replaced so far\.$/.test(await text(p, '#nm-job-landed')), `${tag}: and the page says how many were replaced: ${await text(p, '#nm-job-landed')}`);
          ok(await tex(S.TMP) === before, `${tag}: nothing written by the stopped job`);
          await shot(p, `names-again-stopped-${t}`);
          await p.click('#nm-goon');
          const conf = p.locator('#nm-confirm');
          ok(await conf.waitFor({timeout: 60000}).then(() => true, () => false), `${tag}: the job asks before it replaces a gloss: ${await text(p, '#nm-job')}`);
          ok(/^Replace \d+ gloss(es)?$/.test(await conf.innerText()), `${tag}: with the job's own button: ${await conf.innerText()}`);
          ok(await tex(S.TMP) === before, `${tag}: nothing written before the confirm`);
          await shot(p, `names-again-confirm-${t}`);
          await conf.click();
          const done = await p.waitForFunction(() => /^Done/.test((document.querySelector('#nm-job-line') || {}).textContent || ''), null, {timeout: 60000}).then(() => true, () => false);
          ok(done, `${tag}: the job is followed to its end: ${await text(p, '#nm-job-line')}`);
          ok(/^4 glosses were replaced\.$/.test(await text(p, '#nm-job-landed')), `${tag}: the page says how many were replaced: ${await text(p, '#nm-job-landed')}`);
          const after = await tex(S.TMP);
          const cut = s => s.slice(s.indexOf('\\parnum{۱.۳}'));
          ok(after !== before && cut(after) === cut(before), `${tag}: the two passages are glossed again, the third left as it was`);
          await shot(p, `names-again-done-${t}`);
          await p.click('#nm-close').catch(() => {});
        }

        // ---- NOT A NAME, and back
        await p.locator(`.nm-row[data-name="${SARA}"] .nm-off`).first().click();
        const off = p.locator(`#nm-offlist .nm-row[data-name="${SARA}"]`);
        ok(await off.waitFor({timeout: 15000}).then(() => true, () => false), `${tag}: "Not a name" moves it to the words taken off`);
        ok(/is no longer a name for Parseh: from the next glossing it is glossed as an ordinary word/.test(await text(p, '#nm-notice')) &&
           /2 glossed passages hold this word/.test(await text(p, '#nm-notice')), `${tag}: and says what that does, with the count: ${await text(p, '#nm-notice')}`);
        ok(await p.locator('#nm-empty').count() === 1, `${tag}: the list is empty again and says so`);
        await shot(p, `names-taken-off-${APP ? 'app' : 'computer'}-${t}`);
        await off.locator('.nm-back').click();
        ok(await p.locator(`#nm-list .nm-row[data-name="${SARA}"]`).waitFor({timeout: 15000}).then(() => true, () => false), `${tag}: "Put it back as a name" puts it back`);

        // ---- A VIDEO: the same page, by the same code (the computer and the app, each theme)
        {
          const VID = 'fA6bK2mQ8sT';
          await p.goto(`${S.B}/youtube/v/${VID}/`);
          if (!APP) {
            const vdoor = p.locator('#nmdoor');
            ok(await vdoor.waitFor({timeout: 30000}).then(() => true, () => false) && await vdoor.getAttribute('href') === `/names/video/${VID}/`,
               `${tag}: the player's header has «names», to this video's list`);
          }
          await p.goto(`${S.B}/names/video/${VID}/`);
          ok(await p.locator('#nm-empty').waitFor({timeout: 20000}).then(() => true, () => false) &&
             /while glossing this video/.test(await text(p, '#nm-empty')), `${tag} video: the empty list says what it is: ${await text(p, '#nm-empty')}`);
          const w = (await (await fetch(`${S.B}/youtube/v/${VID}/`)).text()) && await new Deno.Command(PY, {args: ['-c', `
import sys, glob
sys.path[:0] = ['lib', 'youtube/lib']
import booknames
d = glob.glob(sys.argv[1] + '/root/youtube/videos/*/' + sys.argv[2])[0]
print(booknames._passages("video", d)[0][0]["text"].split()[0])`, S.TMP, VID], stdout: 'piped'}).output().then(o => td.decode(o.stdout).trim());
          await p.fill('#nm-add-name', w);
          await p.click('#nm-add button[type=submit]');
          const vr = p.locator('.nm-row').first();
          ok(await vr.waitFor({timeout: 15000}).then(() => true, () => false), `${tag} video: a word added is on its list (${w})`);
          ok(/#t=\d+$/.test(await vr.locator('a.nm-at').getAttribute('href') || ''), `${tag} video: its first place links to a moment of the video (${await vr.locator('a.nm-at').getAttribute('href')})`);
          ok(/caption/.test(await text(p, '.nm-row .nm-met')), `${tag} video: it counts captions: ${await text(p, '.nm-row .nm-met')}`);
          if (APP) {
            const outside = await p.evaluate(() => [...document.querySelectorAll('#nm *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < -1 || r.right > innerWidth + 1); }).length);
            ok(!outside && /This device glosses nothing itself/.test(await text(p, '#nm-notice')), `${tag} video: inside the window, and where glossing again is done`);
          }
          await shot(p, `names-video-${APP ? 'app' : 'computer'}-${t}`);
          if (APP) await backGoes(p, `/youtube/v/${VID}/`, `${tag} video: the app's Back goes to the video`);
        }

        // ---- the first place, in the reader
        await p.goto(S.B + '/books/persian/names-fa/reader/#parseh-chunk-2');
        const went = await p.waitForFunction(() => document.documentElement.getAttribute('data-names-went') === '2', null, {timeout: 20000}).then(() => true, () => false);
        ok(went, `${tag}: a place link goes to that chunk of the reader`);
        const printed = await p.evaluate(() => [...document.querySelectorAll('body *')].filter(e => !e.children.length && e.getClientRects().length && /^\s*[0-9۰-۹]+\.[0-9۰-۹]+\s*$/.test(e.textContent)).map(e => e.textContent.trim()).slice(0, 3));
        ok(printed.includes('1.1'), `${tag}: the reader prints that passage's number so beside it (${printed.join(', ')})`);
        await ctx.close();
      } finally { await S.stop(); }
    }
  }
  ok(!errors.length, 'no page errors' + (errors.length ? ': ' + errors.join(' | ') : ''));
} finally {
  await br.close();
}
console.log(`\nnames_page: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
if (failed) Deno.exit(1);
