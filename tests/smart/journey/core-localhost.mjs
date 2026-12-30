// SPDX-License-Identifier: GPL-3.0-or-later
/* ONE PORT, TWO WAYS IN, AND THE MOVE FROM https://localhost TO http://localhost (lib/localhttp.py): two origins, their stores and a Secure
   cookie are the browser's own, and the way in is chosen on a real connection.  The rules: fn/core-localhost.py. */
import { journey } from '../journey.mjs';

const program = String.raw`
import os, sys
from pathlib import Path
sys.path[:0] = [os.path.abspath(x) for x in ('markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests/lib', '.')]
tmp, port = Path(sys.argv[1]), sys.argv[2]
for d in ('config', 'tls'):
    (tmp / d).mkdir(parents=True, exist_ok=True)
import serve, stores, updater
stores.point(tmp)
serve.TLS_DIR = str(tmp / 'tls')
# the page the updater holds the port with, on a port of its own: both ways too
class Apply:
    st, job = {'said': 'copying'}, {'from': 'a0.6.4', 'to': 'a0.7.0'}
page = updater._StatusServer(Apply(), '127.0.0.1', 0, 'https', list(serve.make_cert()))
at = next(v for v in vars(page).values() if hasattr(v, 'server_address')).server_address[1]
(tmp / 'updater.part').write_text(str(at))
os.replace(tmp / 'updater.part', tmp / 'updater')
sys.argv = ['serve.py', '--local', port]
serve.main()
`;
const local = (origin, kept) => ({origin, localStorage: Object.entries(kept).map(([name, value]) => ({name, value}))});

journey('core: this computer moves from https to http://localhost', {install: {program, args: ['{tree}', '{port}'], ready: '/settings/api/ping', env: {PYTHONUNBUFFERED: '1'}}}, async t => {
  const NEW = 'http://localhost:' + t.srv.port, OLD = 'https://localhost:' + t.srv.port, browser = t.page.context().browser(), errors = [];
  t.has(t.srv.log(), /http:\/\/localhost:\d+\/\s+\(this machine\)/, 'the address printed for this computer');
  const person = async (kept, init) => {
    const ctx = await browser.newContext({ignoreHTTPSErrors: true, storageState: {cookies: [], origins: kept}});
    if (init) await ctx.addInitScript(init);
    const page = await ctx.newPage();
    page.setDefaultTimeout(30000);
    page.on('pageerror', e => errors.push(String(e)));
    return {ctx, page, ends: url => t.until('the page at ' + url, () => page.url() === url)};
  };

  // a person's browser, with what it kept at the old address
  const kept = {bk_rate: '1.25', 'bk_edits:/books/fa/a-book/': '{"p1s2":{"t0":1.5,"t1":3.25}}', 'bk_pos:/books/fa/a-book/': '{"i":42}'};
  const {ctx, page, ends} = await person([local(OLD, {...kept, parseh_theme: 'dark'}), local(NEW, {parseh_theme: 'light'})]);
  await page.goto(OLD + '/settings/?from=bookmark');
  await ends(NEW + '/settings/?from=bookmark');
  const now = await page.evaluate(() => ({secure: isSecureContext, kept: {...localStorage}}));
  t.eq([now.secure, Object.keys(kept).map(k => now.kept[k])], [true, Object.values(kept)], 'the old address leads to the same page of the new one, with all it kept');
  t.eq([now.kept.parseh_theme, !!now.kept.parseh_moved_from], ['light', true], 'what the new one had stays, and the move is noted');
  t.eq((await ctx.cookies(OLD)).filter(c => c.name === 'parseh_moved_' + t.srv.port).map(c => c.secure), [true], 'the old one is marked as moved');
  const seen = [];
  page.on('response', r => seen.push([r.status(), r.url()]));
  await page.goto(OLD + '/youtube/?a=b');
  await ends(NEW + '/youtube/?a=b');
  t.eq([seen.some(([s, u]) => s === 302 && u.startsWith(OLD + '/youtube/')), seen.filter(([, u]) => u.includes('/__move'))], [true, []], 'from then on it goes straight there');
  t.eq([(await ctx.request.get(OLD + '/settings/api/ping')).status(), (await ctx.request.get(`http://127.0.0.1:${t.srv.port}/settings/api/ping`)).status()], [200, 200], 'a script of an old tab is answered over https, and http on the same port');
  await t.until('the updater\'s page', () => Deno.statSync(t.srv.tree + '/updater').isFile);
  const at = await Deno.readTextFile(t.srv.tree + '/updater');
  t.eq([(await (await ctx.request.get(`http://127.0.0.1:${at}/settings/api/update/state`)).json()).helper, (await (await ctx.request.get(`https://127.0.0.1:${at}/settings/api/ping`)).json()).updating], [true, true], 'while Parseh is updated its port answers both ways too');
  await ctx.close();

  // an app installed from the old address
  const app = await person([local(OLD, {bk_gap: '0.8'})], () => {
    const real = window.matchMedia.bind(window);
    window.matchMedia = q => /display-mode:\s*standalone/.test(q) ? {matches: true, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}} : real(q);
  });
  await app.page.goto(OLD + '/?mode=mobile');
  await app.page.waitForSelector('#app:not([hidden])');
  const told = await app.page.evaluate(() => ({text: document.getElementById('app').textContent, n: document.getElementById('carried').textContent, gap: localStorage.getItem('bk_gap')}));
  t.has(told.text, /install Parseh again from/i, 'the installed app is told to install again');
  t.eq([told.text.includes(NEW + '/'), told.n, told.gap], [true, '1', '0.8'], 'from the new address, with what it kept carried all the same');
  await app.page.click('#go');
  await app.ends(NEW + '/');
  t.eq(await app.page.evaluate(() => localStorage.getItem('parseh_mode')), 'mobile', 'and "Go on" goes on to the page asked for');
  await app.ctx.close();
  t.eq(errors, [], 'no page threw an error');
});
