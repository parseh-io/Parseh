// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done, eq, helper, onPage, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/read_last_fixes.mjs
//      UIREAD_ROOT=<another tree> runs the same checks against that tree's pages.
//
// THE LAST FIXES OF BOOKS AND VIDEOS IN a0.8.7, on the real server (tests/glossjob_harness.py):
//  1.5) the names page's "Back" goes back to the book's or the video's own tab, still where it was
//  1.6) on a phone and in the app, the dictionary's switch off: a tap on a chunk nobody glossed opens its cloud
//  2.4) the computer's own Add a book and Add a video: what this computer lacks and a paired one has is sent there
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

// READLAST=1.6 runs one item alone
const only = Deno.env.get('READLAST') || '', wants = k => !only || only === k;

if (wants('1.5')) {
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
}

if (wants('1.6')) {
// the same book, its second chunk without a gloss
const SRC = await Deno.makeTempDir() + '/persian'; await Deno.mkdir(SRC);   // the harness reads the language off the folder
await helper('the fixture book copied', 'cp', ['-r', F + 'books/persian/names-fa', SRC], {makes: [SRC + '/names-fa/ch1.tex']});
{ const f = SRC + '/names-fa/ch1.tex', s = await Deno.readTextFile(f), l = s.split('\n'), i = l.findIndex(x => x.includes('It was raining.'));
  l[i] = l[i].replace(/^(\\ch\{\}\{[^}]*\}).*$/, '$1{}{}{}'); await Deno.writeTextFile(f, l.join('\n')); }
const blank = async tree => {
  const o = await new Deno.Command(PY, {cwd: ROOT, args: ['tests/glossjob_harness.py', 'build', tree, '--book', SRC + '/names-fa'], stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(td.decode(o.stderr));
};
const A = await up(blank, '--fake=0', '--app');
async function tap(dark, ready) {
  const p = await open(A.base, '/books/persian/names-fa/reader/', {w: 390, app: true, dark, dict: '0'});
  const t = ready ? 'switch off' : 'nothing set up';
  await onPage(p, () => window.ParsehMobileReader && document.documentElement.classList.contains('m-reader') && document.querySelector('.row[data-c]'), null, t + ': the reader is drawn');
  await p.waitForTimeout(1200);      // the page's own questions about its dictionary, answered before the test sets their answer
  await p.evaluate(r => { DICT.ready = r; DICT.words = r; DICT.on = false; MT.ready = false; }, ready);
  const n = await p.evaluate(() => { const i = SRC.findIndex(s => !s[3] && !s[4] && !s[5]); return i; });
  const fa = p.locator(`.pass.p2 .row[data-c="${n}"] .fa`);
  await fa.scrollIntoViewIfNeeded(); await fa.tap();
  check(await p.waitForSelector('#cloud', {state: 'visible', timeout: 4000}).then(() => true, () => false), `${t}: the tap opens the chunk's cloud`);
  check(/nothing glossed here yet/.test(await p.textContent('#cloud')), t + ': which says nothing is glossed');
  if (!ready) { eq(await p.evaluate(() => { const a = document.querySelector('#cloud .dnone a'); return a && a.getAttribute('href'); }), '/m/settings/reading/', t + ': the way to set one up is this device\'s own page'); }
  await fa.tap();
  check(await p.waitForSelector('#cloud', {state: 'hidden', timeout: 4000}).then(() => true, () => false), t + ': a second tap closes it');
  if (ready) {
    await fa.tap(); await p.click('#cloud .mkdict');
    check(await p.waitForSelector('.m-dsheet', {timeout: 4000}).then(() => true, () => false), t + ': its dictionary button opens the sheet');
    await p.keyboard.press('Escape'); await p.waitForSelector('.m-dsheet', {state: 'detached'}).catch(() => {});
    const g = p.locator(`.pass.p2 .row[data-c="${n - 1}"] .fa`); await g.tap();
    check(await p.locator('#cloud').isHidden(), t + ': a glossed chunk\'s tap is as it was');
  }
  await p.context().close();
}
await Promise.all([part('switch off', () => tap(false, true)), part('nothing set up', () => tap(true, false))]);
await A.stop();
}

if (wants('2.4')) {
// nothing installed here, one paired computer that can gloss, "send heavy jobs" on
let T = '';
const C = await up(async tree => { T = tree; await build('persian/names-fa', 'persian/fA6bK2mQ8sT')(tree);
  await Deno.mkdir(tree + '/config/sync', {recursive: true}); await Deno.writeTextFile(tree + '/config/sync/jobs-switches.json', '{"send": true}');
  await Deno.writeTextFile(tree + '/config/fake-partner.json', JSON.stringify([{name: 'Study computer', can: true, levels: ['dictionary']}])); }, '--partner');
async function add(kind) {
  const p = await open(C.base, kind === 'book' ? '/books/add/?path=new' : '/youtube/add/?src=yt', {dark: kind === 'video'});
  const [say, go, part2] = kind === 'book' ? ['#mkownsay', '#mkown', '#mkpart'] : ['#ownsay', '#empty', '#emptypart'];
  if (kind === 'video') await p.click('#q2 .path[data-by="own"]');
  await p.waitForSelector(go); await p.selectOption('#lang', 'fa');
  if (kind === 'book') {
    await p.fill('#title', 'کتاب فرستاده'); await p.fill('#title_latin', 'Ketab-e ferestade'); await p.fill('#chtext', 'من کتاب را خواندم. او به خانه رفت.');
  } else {
    await p.fill('#url', 'https://www.youtube.com/watch?v=SentAway024');
    await p.evaluate(() => { for (const i of ['ov_title', 'ov_channel']) { const e = document.getElementById(i); e.value = 'Sent'; e.dispatchEvent(new Event('input', {bubbles: true})); } });
    await p.fill('#transcript', '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n');
  }
  await onPage(p, s => /sent to a computer of yours/.test(document.querySelector(s).textContent), say, kind + ': the page says it can be sent to a paired computer');
  check(!(await p.isDisabled(go)) && !(await p.isDisabled(part2)), kind + ': both of Parseh\'s buttons can be pressed');
  check(/send it to a computer/.test(await p.textContent(go)), kind + ': and the first says what it does: ' + await p.textContent(go));
  await p.click(go);
  await p.getByRole('button', {name: 'Send to Study computer', exact: true}).click({timeout: 30000});
  await p.waitForURL(/(\/reader\/|\/youtube\/v\/[^/]+\/)(#parseh-gloss)?$/, {timeout: 30000});
  const jobs = JSON.stringify(await p.evaluate(k => fetch(k === 'book' ? location.pathname + '__glossjob/state' : '/youtube/api/glossjob/state', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(k === 'book' ? {} : {video: location.pathname.split('/')[3]})}).then(r => r.json()).then(j => j.lent), kind));
  check(/waiting|taken/.test(jobs || ''), kind + ': the job is sent, and the page it opens knows it: ' + String(jobs).slice(0, 160));
  await p.context().close();
}
await Promise.all(['book', 'video'].map(k => part('add a ' + k, () => add(k))));
await part('add to a book', async () => {
  const p = await open(C.base, '/books/add/?path=extend');
  await p.waitForSelector('#addinto option[value*="names-fa"]', {state: 'attached'});
  await p.selectOption('#addinto', await p.getAttribute('#addinto option[value*="names-fa"]', 'value'));
  await p.fill('#aptext', 'او به خانه رفت.');
  await onPage(p, () => !document.querySelector('#addown').disabled, null, 'add to a book: the button is on');
  check(/send it to a computer/.test(await p.textContent('#addown')), 'add to a book: and says it sends: ' + await p.textContent('#addown'));
  await p.click('#addown'); await p.getByRole('button', {name: 'Send to Study computer', exact: true}).click({timeout: 30000});
  check(await p.waitForSelector('#ownstarted').then(() => true, () => false), 'add to a book: what was added is sent');
  await p.context().close();
});
// no paired computer: as it was, nothing to press
await Deno.writeTextFile(T + '/config/fake-partner.json', '[]');
await part('no paired computer', async () => {
  const p = await open(C.base, '/youtube/add/?src=yt'); await p.click('#q2 .path[data-by="own"]'); await p.selectOption('#lang', 'fa');
  await onPage(p, () => /\w/.test(document.querySelector('#ownsay').textContent) && !/Looking at/.test(document.querySelector('#ownsay').textContent), null, 'none: what is installed is said');
  check(await p.isDisabled('#empty'), 'none: nothing can gloss it, the button is off');
  await p.goto(C.base + '/youtube/add/?src=yt&by=empty'); await p.click('#q2 .path[data-by="own"]'); await p.selectOption('#lang', 'fa');
  await onPage(p, () => document.querySelector('#empty').disabled, null, 'none: off again on Parseh\'s way'); await p.click('#q2 .path[data-by="empty"]');
  check(!(await p.isDisabled('#empty')), 'none: "Start it empty", chosen after, can be pressed');
  await p.context().close();
});
await C.stop();
}

eq([...new Set(errors)], [], 'no page error');
await browser.close();
done();
