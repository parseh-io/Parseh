// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT THE COMPUTER MAKES WHEN IT IS ASKED, SLOWLY, with the browser's worker in between: a document's HTML page, longer in the making than the
   worker's whole patience, and a document's LaTeX drawings, made after the page is open.  And the way back from a page that does not come. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3', GONE = 'Parseh cannot be reached';
let TREE;
const install = {harness: 'tests/mobile_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/', build: async tree => {
  const r = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], cwd: ROOT}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr).slice(-1500));
  TREE = tree;
}};
const doc = async (t, title, text = 'A page nobody kept.') => '/studio/doc/' + (await t.post('/studio/api/docs', {markdown: `---\ntitle: ${title}\nlang: en\ntarget: it\n---\n\n${text}\n`})).meta.id;
async function phone(t) {
  const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}), p = t.page = await ctx.newPage();
  p.setDefaultTimeout(60000);
  await p.goto(t.base + '/?mode=mobile');
  await t.until('the worker in charge', () => p.evaluate(() => navigator.serviceWorker.ready.then(() => !!navigator.serviceWorker.controller)));
  return {p, ctx, browser};
}

journey('offline: a page slower to make than the worker waits', {install}, async t => {
  const {p, ctx, browser} = await phone(t), id = await doc(t, 'A page for students'), plain = await doc(t, 'Plain');
  await p.evaluate(() => localStorage.setItem('parseh_mode', 'browser'));
  await p.goto(t.base + id);
  const moves = [], here = async q => [await q.evaluate(() => location.pathname), await q.textContent('article.sheet') !== '', await q.title()];
  const q = await ctx.newPage();
  await q.goto(t.base + plain);
  const [mine, other] = [await here(p), await here(q)];
  for (const x of [p, q]) x.on('framenavigated', f => f === x.mainFrame() && moves.push(f.url()));
  await Deno.writeTextFile(TREE + '/export-delay', '35');
  const t0 = Date.now();
  await p.tap('details.dropdown > summary:text-is("Download ▾")');
  const got = [p.waitForEvent('download', {timeout: 120000}), q.waitForEvent('download', {timeout: 120000})];
  await p.tap('#dl-html');
  await q.evaluate(u => { location.href = u; }, plain.replace('/doc/', '/download/') + '/html');
  await p.waitForSelector('header.topbar .made-work .bar.loose');
  t.eq(await p.textContent('header.topbar .made-work .made-say'), 'Making the HTML page of “A page for students”…', 'pressed: a bar says what is being made');
  await t.until('the worker\'s first patience over', () => Date.now() - t0 > 8000);
  t.eq([await p.isVisible('header.topbar .made-work .bar.loose'), await here(p), await here(q)], [true, mine, other], 'eight seconds on it is still said, and the page is the document; so is the one whose link was followed');
  const files = [];
  for (const g of got) files.push(await Deno.readTextFile(await (await g).path()));
  t.ok(Date.now() - t0 >= 35000, 'both files come once the computer has made them', Date.now() - t0);
  t.eq([/A page for students/.test(files[0]), /Plain/.test(files[1]), ...files.map(f => f.trim().endsWith('</html>'))], [true, true, true, true], 'each its own page, whole');
  await t.until('the bar gone', async () => !await p.locator('.made-work').count());
  t.eq([await here(p), await here(q), moves], [mine, other, []], 'and neither page went anywhere');
  await Deno.remove(TREE + '/export-delay');
  await browser.close();
});

journey('offline: drawings still to make, and the way back', {install}, async t => {
  const {p, browser} = await phone(t), waiting = () => p.locator('#sheet [data-latex-pending]').count();
  const drawn = await doc(t, 'Drawn late', 'Two in a line: [$a_{88}$]{latex} and [$b_{88}$]{latex}.\n\n' + [1, 2, 3, 4].map(n => `::::latex\n$\\displaystyle\\sum_{k=1}^{${n}88} k$\n::::`).join('\n\n'));
  await Deno.writeTextFile(TREE + '/latex-delay', '2');
  const t0 = Date.now();
  await p.goto(t.base + drawn);
  await p.waitForSelector('#sheet [data-latex-pending]', {state: 'attached'});
  const took = Date.now() - t0, first = [await waiting(), await p.textContent('.latex-waiting-say')];
  t.ok(took < 5000 && first[0] === 6 && /^Making the LaTeX drawings: \d of 6$/.test(first[1]), 'the page opens before its drawings are made, and says how many are', [took, first]);
  await t.until('all made', async () => !await waiting());
  t.eq([await p.evaluate(() => [...document.querySelectorAll('#sheet figure.latex img')].filter(i => i.complete && i.naturalWidth).length), await p.locator('#sheet img.latex-inline').count(), await p.textContent('.latex-waiting-say'), await p.evaluate(() => location.pathname)],
    [4, 2, 'The 6 LaTeX drawings are made.', drawn], 'they come into the page as they are made, and it never left the document');
  await Deno.remove(TREE + '/latex-delay');
  await p.reload();
  await p.waitForSelector('#sheet figure.latex img');
  t.eq([await waiting(), await p.locator('.latex-waiting').count()], [0, 0], 'opened again: nothing waits');

  const from = await doc(t, 'Not opened either'), to = await doc(t, 'Never opened before'), tried = () => p.evaluate(() => { const e = document.getElementById('tried'); return e.hidden ? '' : e.textContent; });
  await p.goto(t.base + from);
  t.srv.pause();
  await p.goto(t.base + to);
  t.eq([await p.textContent('h1'), await p.isVisible('#back'), await p.textContent('#back'), await p.textContent('#again'), await tried()], [GONE, true, 'Go back', 'Try again', ''], 'the computer silent: the page that says so offers Try again and Go back, and says of no try');
  await p.evaluate(() => { new MutationObserver(() => { const a = document.getElementById('again'), t = document.getElementById('tried'); if (a.textContent === 'Trying…') sessionStorage.setItem('__tries', JSON.stringify([a.disabled, t.hidden ? '' : t.textContent])); }).observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true}); });
  await p.locator('#again').tap({noWaitAfter: true});
  await t.until('it said that it tried', () => p.evaluate(() => /^Still cannot reach it\. Tried again at \S.*\.$/.test((document.getElementById('tried') || {}).textContent || '')).catch(() => false));
  t.eq([await p.evaluate(() => JSON.parse(sessionStorage.getItem('__tries'))), await p.textContent('#again'), await p.isEnabled('#again'), await p.evaluate(() => location.pathname)], [[true, 'Asking the computer…'], 'Try again', true, to], 'pressed, it says that it is asking; then when it tried, ready for another try at the same address');
  t.srv.resume();
  await p.tap('#again');
  await t.until('the page', () => p.evaluate(() => !document.getElementById('again') && /Never opened/.test(document.title)).catch(() => false));
  await p.goto(t.base + from);
  t.srv.pause();
  await p.goto(t.base + to);
  t.eq([await p.textContent('h1'), await tried()], [GONE, ''], 'opened another time, the computer silent again: it does not say that anybody tried');
  t.srv.resume();
  await p.tap('#back');
  await t.until('the page before', () => p.evaluate(u => location.pathname === u && !!document.querySelector('article.sheet') && /Not opened either/.test(document.title), from).catch(() => false));
  t.ok(true, 'Go back: the page the person was on');
  await browser.close();
});
