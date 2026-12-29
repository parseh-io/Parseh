// SPDX-License-Identifier: GPL-3.0-or-later
/* A NOTICE NEVER COVERS WHAT CLOSES WHAT IS OPEN (a0.8.8; lib/devkit.js railCovers, docs/app-ui.md).  A device's job
   notices ("The review is ready", "Review taken in") lay over the review dialog's Close until each was put away.
   On the launcher's device (tests/lib/applaunch.mjs), by touch, in the app's own form: a phone upright and sideways, a
   tablet upright and sideways, light and dark, on a reader.  The dialog is the page's own (lib/glossreview.js), its
   answers and the news canned (page.route), everything else the page's:

     1. two results arrive while the dialog is open, its answers taken in: wherever the dialog is scrolled, Close is
        what a finger on it touches; neither is said to be seen; Close closes; then both are there, and said to be seen
     2. the notices there first, the dialog opened over them: Close again, and Escape and the app's Back
     3. a notice's own × puts it away, and the last one the rail
     4. one of the kit's sheets and one of its dialogs: their × and buttons
     5. a sheet beside the notices (a tablet sideways) leaves them where they are

   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_notices.mjs */
import { startDevice } from './lib/applaunch.mjs';
import { check, tap, until, still, sleep, done } from './lib/check.mjs';

const SHOTS = Deno.env.get('SHOTS');
const dev = await startDevice({tree: 'seeded', form: 'phone', headless: true});
const p = dev.page;
const NEWS = [['a', 'The review is ready'], ['b', 'Review taken in']].map(([c, title]) => (
  {id: c.repeat(24), state: 'done', title, text: 'cane: 1 passage, on Desk computer.', link: '/m/settings/jobs/'}));
let news = [], seen = [];
await p.route('**/__jobs/news', r => r.fulfill({json: {ok: true, news: news.filter(n => !seen.includes(n.id))}}));
await p.route('**/__jobs/news/seen', r => { seen.push(...r.request().postDataJSON().ids); return r.fulfill({json: {ok: true}}); });
const job = {state: 'done', asked_at: 1, at: 2, taken_by: 'desk', taken_by_name: 'Desk computer'};
await p.route('**/__review/state', r => r.fulfill({json: {ok: true, device: true, say: 'Prepared on a computer.', glossed: 3, marked: 3,
  recorded: 3, chunks: 3, tokens: 900, own: 3, sends: [{id: 'desk', name: 'Desk computer'}],
  prepare_job: {...job, result: {chunks: 3, part: 'the whole book', folder: '/home/someone/Parseh/review/book', request: 'Parseh request'}},
  take_job: {...job, result: {line: '3 changed', changed: [1, 2, 3].map(n => ({n, fa: 'cane', before: {en: 'that is barking'},
    after: {en: 'that barks'}, why: 'the relative clause'}))}}}}));

const CLOSE = '.pr-box .pr-row:last-child > button';
const cards = () => p.evaluate(() => [...document.querySelectorAll('.dk-notice')].filter(n => n.getClientRects().length &&
  getComputedStyle(n).visibility !== 'hidden').map(n => n.querySelector('a').firstChild.textContent));
const said = () => p.evaluate(() => { const r = document.querySelector('.pr-box'); return !!r && /Taken in on Desk computer/.test(r.textContent); });
const ask = () => p.evaluate(() => Devkit.news());
/* What a finger at the middle of `sel` touches, at every place its box can be scrolled to: the names of what is over it. */
const over = (sel, scroller) => p.evaluate(async ([sel, scroller]) => {
  const e = [...document.querySelectorAll(sel)].pop(), s = document.querySelector(scroller), out = [];
  if (!e) return ['no ' + sel];
  let on = 0;
  for (let y = 0; ; y += 24) {
    if (s) s.scrollTop = y;
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const b = e.getBoundingClientRect(), x = b.left + b.width / 2, m = b.top + b.height / 2;
    if (m > 0 && m < innerHeight) { on++; const h = document.elementFromPoint(x, m); if (h !== e && !e.contains(h)) out.push((h && (h.className || h.tagName)) + ' at ' + Math.round(m)); }
    if (!s || s.scrollTop + s.clientHeight >= s.scrollHeight - 1) break;
  }
  return on ? [...new Set(out)] : ['never on the screen'];
}, [sel, scroller]);
const openReview = async what => {
  await p.evaluate(() => ParsehReview.open({url: w => '__review/' + w, body: {}, noun: 'book'}));
  await until(said, what + ': the dialog, the answers taken in', {ms: 8000});
};
const gone = () => p.evaluate(() => !document.querySelector('.pr-box'));

try {
  for (const form of ['phone', 'phone-sideways', 'tablet', 'tablet-sideways']) for (const theme of ['light', 'dark']) {
    const at = `${form}, ${theme}`;
    console.log('\n' + at);
    await dev.turn(form);
    news = []; seen = [];
    await dev.open(dev.seeded.readers.en);
    await p.evaluate(t => document.documentElement.setAttribute('data-theme', t), theme);
    await until(() => p.evaluate(() => !!(window.Devkit && window.ParsehReview)), 'the kit and the review', {ms: 8000});
    // the system's own notification refused, so the result belongs on the page (as tests/app_android_findings.mjs)
    await p.evaluate(() => { window.ParsehApp = {...window.ParsehApp, notify: async () => ({shown: false})}; });

    // 1. they come while it is open
    await openReview(at);
    news = NEWS; await ask();
    await until(() => p.evaluate(() => document.querySelectorAll('.dk-notice').length === 2), 'the two results', {ms: 5000});
    let o = await over(CLOSE, '.pr-back');
    check(!o.length, `${at}: two results come while the review is open: nothing lies over its Close`, o);
    check(!seen.length, `${at}: they are not said to be seen while they wait`, seen);
    if (SHOTS) await p.screenshot({path: `${SHOTS}/${form}-${theme}-1-open.png`});
    if (o.length) await p.evaluate(s => [...document.querySelectorAll(s)].pop().click(), CLOSE);
    else await tap(p, CLOSE, 'Close');
    await until(gone, 'the dialog closed', {ms: 3000});
    await until(async () => (await cards()).length === 2, 'both notices once it is closed', {ms: 3000});
    await until(() => seen.length >= 2, 'both said to be seen', {ms: 5000});
    check(true, `${at}: closed, and both notices are there and said to be seen`);
    if (SHOTS) await p.screenshot({path: `${SHOTS}/${form}-${theme}-2-closed.png`});

    // 2. they are there first
    for (const way of ['Close', 'Escape', 'Back']) {
      await openReview(at);
      o = await over(CLOSE, '.pr-back');
      check(!o.length, `${at}: opened over two notices: nothing lies over its Close (${way})`, o);
      if (way === 'Escape') await p.keyboard.press('Escape');
      else if (way === 'Back') await dev.back();
      else if (o.length) await p.evaluate(s => [...document.querySelectorAll(s)].pop().click(), CLOSE);
      else await tap(p, CLOSE, 'Close');
      await until(gone, way + ' closes the dialog', {ms: 3000});
      await until(async () => (await cards()).length === 2, 'the notices back after ' + way, {ms: 3000});
      check(true, `${at}: ${way} closes the review, and the notices are back`);
    }

    // 4. the kit's own sheet and dialog, each with the notices there first
    for (const kind of ['sheet', 'dialog']) {
      await p.evaluate(k => { window.__s = Devkit.sheet({title: 'A ' + k, dialog: k === 'dialog', content: '<p>words</p>'.repeat(30),
        actions: [{label: 'Shut it', primary: true}]}); }, kind);
      await still(() => p.evaluate(() => JSON.stringify(__s.el.getBoundingClientRect())), 'the ' + kind + ' in its place', {quiet: 300, ms: 4000});
      for (const [sel, name] of [['.dk-sheet[data-dkit] .dk-x', '×'], ['.dk-sheet[data-dkit] .dk-sheet-foot button', 'its button']]) {
        o = await over(sel, '.nothing');
        check(!o.length, `${at}: a kit ${kind}: nothing lies over ${name}`, o);
      }
      if (form === 'tablet-sideways' && kind === 'sheet')
        check((await cards()).length === 2, `${at}: a sheet beside the notices leaves them where they are`, await cards());
      await p.evaluate(() => __s.close());
      await until(async () => (await cards()).length === 2, 'the notices back after the ' + kind, {ms: 3000});
    }

    // 3. put away by their own ×
    await tap(p, '.dk-notice button >> nth=0', 'the first notice\'s ×');
    const left = await cards();
    check(left.length === 1 && left[0] === NEWS[1].title, `${at}: a notice's × puts that one away`, left);
    await tap(p, '.dk-notice button', 'the other\'s ×');
    await sleep(100);
    check(await p.evaluate(() => !document.querySelector('.dk-notices')), `${at}: and the last one, the rail`);
  }
} finally { await dev.close(); }
done();
