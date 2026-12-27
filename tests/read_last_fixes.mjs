// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done, eq, onPage, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/read_last_fixes.mjs
//      UIREAD_ROOT=<another tree> runs the same checks against that tree's pages.
//
// THE LAST FIXES OF BOOKS AND VIDEOS IN a0.8.7, on the real server (tests/glossjob_harness.py):
//  1.5) the names page's "Back" goes back to the book's or the video's own tab, still where it was
const ROOT = Deno.env.get('UIREAD_ROOT') || await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', KEY = 'glossjob-test-key-0123456789abcdefghij';
const F = ROOT + '/tests/fixtures/', td = new TextDecoder();
const build = (book, video) => async tree => {
  const o = await new Deno.Command(PY, {cwd: ROOT, args: ['tests/glossjob_harness.py', 'build', tree, '--book', F + 'books/' + book, '--video', F + 'videos/' + video],
                                        stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(td.decode(o.stderr));
};
const up = (b, ...args) => startServer({root: ROOT, harness: ROOT + '/tests/glossjob_harness.py', build: b, ready: '/__version', args: ['serve', '{tree}', '{port}', ...args], guard: false});
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined});
const errors = [];
async function open(base, path, {w = 1280, dark = false, app = false, dict = '1'} = {}) {
  const ctx = await browser.newContext({viewport: {width: w, height: w < 600 ? 844 : 900}, colorScheme: dark ? 'dark' : 'light', serviceWorkers: 'block',
                                        ...(w < 600 ? {isMobile: true, hasTouch: true} : {})});
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: base}]);
  await ctx.addInitScript(([t, d]) => { try { localStorage.setItem('parseh_theme', t); localStorage.setItem('yt_dict', d); localStorage.setItem('bk_dict', d); } catch (_e) { /* */ } }, [dark ? 'dark' : 'light', dict]);
  const p = await ctx.newPage();
  p.setDefaultTimeout(15000);
  p.on('pageerror', e => errors.push(e.message));
  await p.addLocatorHandler(p.locator('.pf-bar .pf-stay'), async l => { await l.click(); });
  await p.goto(base + path);
  return p;
}
async function part(name, f) { try { await f(); } catch (e) { check(false, name + ' ran to its end: ' + String(e.message).split('\n')[0]); } }

// 1.5
const S = await up(build('persian/names-fa', 'persian/fA6bK2mQ8sT'), '--fake=0');
async function back(kind) {
  const p = await open(S.base, kind === 'book' ? '/books/persian/names-fa/reader/' : '/youtube/v/fA6bK2mQ8sT/', {dark: kind === 'video'});
  await p.waitForSelector('#nmdoor');
  await p.evaluate(() => { window.stillHere = true; });
  const [n] = await Promise.all([p.context().waitForEvent('page'), p.click('#nmdoor')]);
  await n.waitForSelector('#nm-add'); await n.click('.nm-backlink');
  await until(() => n.isClosed(), kind + ': "Back" closes the names tab it was opened in');
  eq(p.context().pages().length, 1, kind + ': the ' + kind + ' is open once');
  check(await p.evaluate(() => window.stillHere === true), kind + ': in the tab it was in, never loaded again');
  // opened on its own, there is nothing to go back to: the link is followed
  const q = await open(S.base, kind === 'book' ? '/names/book/persian/names-fa/' : '/names/video/fA6bK2mQ8sT/');
  await q.waitForSelector('#nm-add'); await q.click('.nm-backlink');
  await until(() => q.url().includes(kind === 'book' ? '/reader/' : '/youtube/v/'), kind + ': the names page opened on its own: the link is followed');
  await p.context().close(); await q.context().close();
}
await Promise.all(['book', 'video'].map(k => part('the ' + k, () => back(k))));
await S.stop();

eq([...new Set(errors)], [], 'no page error');
await browser.close();
done();
