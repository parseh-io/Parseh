// SPDX-License-Identifier: GPL-3.0-or-later
// Settings -> Models (a0.8.7) driven with the REAL models, on Parseh's real handler, page and routes over a temporary
// tree (tests/glossmodel_harness.py).  With no KEEP, in a set-up that has the light model: a, b (installed already), d, e
// and f on a throwaway copy, nothing fetched.  With KEEP the models are fetched there and kept.
//   a) the hub's door is "Models"; the page has the three sections, each optional, each saying its size
//   b) the light sentence model: Install fetches it from Hugging Face, names its layer, and says installed
//   c) the writing model: a named size is installed and asked its questions; the page says what it earned per
//      language and how long a page of a book takes at most
//   d) a file of the person's own, from another device let in: refused in words
//   e) 1280 and 390, light and dark, the computer's layout and the phone form: no sideways scroll; SHOTS=<dir>
//   f) Remove asks first, then the light model is gone
//   g) STOPAT=<MB>: the size's Install is stopped once that much arrived, the server is restarted, the button says
//      "Go on: … fetched", and the download goes on from what arrived (never from 0)
//   h) OWN=<path of a .gguf>: "Try it" with a file of one's own on the computer: asked, and said to be your own file
//   KEEP=<folder> STT=<stt folder> LLAMA=<python> DATA=<tree> SIZE=small CHROME_BIN=... PARSEH_PYTHON=python3 \
//     deno run --allow-all tests/glossmodel_door.mjs
import {chromium} from 'npm:playwright-core@1.52.0';
import { assert, done, eq, has, helper, skip, sleep, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
const HAS = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };
let KEEP = Deno.env.get('KEEP'), MINE = '';
const STT = Deno.env.get('STT') || (KEEP || !HAS(root + '/stt') ? '' : root + '/stt'), LLAMA = Deno.env.get('LLAMA') || '';
const DATA = Deno.env.get('DATA') || '', SIZE = Deno.env.get('SIZE') || 'small', SHOTS = Deno.env.get('SHOTS') || '';
// the install asks some 950 questions: about 50 min at a 1-minute load of 10, over an hour at 20 and more
const EARN_MS = Number(Deno.env.get('EARN_MINUTES') || 180) * 60000;
const STOPAT = Number(Deno.env.get('STOPAT') || 0) * 1e6, OWN = Deno.env.get('OWN') || '';
// Without KEEP: a throwaway copy of the light model the set-up has (nothing is fetched, and Remove is driven on it)
if (!KEEP) {
  if (!HAS(root + '/glossmodel/sentence') || !HAS(root + '/stt')) skip('no light model and speech program here (glossmodel/, stt/: the full set-up\'s), and KEEP=<folder> is not given');
  KEEP = MINE = await Deno.makeTempDir({prefix: 'parseh-glossmodel-keep-'});
  await helper('a copy of the light model', 'cp', ['-rL', root + '/glossmodel', KEEP + '/glossmodel']);
  await Deno.remove(KEEP + '/glossmodel/writing.json').catch(() => {});      // the writing model is asked by hand alone
}
async function startHarness(args) {
  const srv = await startServer({harness: 'tests/glossmodel_harness.py', args, ready: 'READY'});
  return {info: srv.info, log: srv.log, stop: () => srv.stop()};
}

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
const text = (page, sel) => page.$eval(sel, e => e.innerText);
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}

async function computer() {
  console.log('# from the computer');
  const args = [KEEP];
  if (STT) args.push('--stt', STT);
  if (LLAMA) args.push('--llama', LLAMA);
  if (DATA) args.push('--data', DATA);
  let h = await startHarness(args);
  let url = `http://127.0.0.1:${h.info.port}`;
  const context = await browser.newContext({viewport: {width: 1280, height: 900}});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  const open = async () => { await page.goto(url + '/settings/sentence-model/'); await page.waitForSelector('#sm section'); };
  const writing = async () => (await page.evaluate(async () => (await (await fetch('/settings/api/sentence-model/state',
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})).json()).writing));
  try {
    // a
    await page.goto(url + '/settings/');
    has(await text(page, 'a.door[href="/settings/sentence-model/"]'), 'Models', 'the hub has the door');
    await open();
    has((await text(page, 'h1')).toLowerCase(), 'models', 'the page is Models');
    for (const s of ['[data-lm]', '[data-wm]']) assert(await page.$(s), 'the section ' + s + ' is there');
    has(await text(page, '[data-lm]'), 'no PyTorch', 'the light model says it needs no PyTorch');
    has(await text(page, '[data-wm]'), 'It is optional', 'the writing model says it is optional');
    assert(!/LM likelihood/i.test(await text(page, '[data-wm]')), 'its box sends nobody to LM likelihood');
    await shot(page, 'a-before-1280-light');
    // b
    if (MINE) assert(!(await page.$('[data-lm-state="absent"]')), 'the set-up\'s light model is installed (never fetched here: its program is the set-up\'s own)');
    if (await page.$('[data-lm-state="absent"]')) {
      has(await text(page, '#lm-get'), 'MB to fetch', 'Install names its size');
      await page.click('#lm-get');
      await until(async () => (await text(page, '[data-lm]')).includes('Fetching'), 'the bar names what is fetched', {ms: 60000});
      await shot(page, 'b-installing-1280-light');
    }
    await page.waitForSelector('[data-lm-state="installed"]', {timeout: 900000});
    has(await text(page, '[data-lm-kept]'), 'MB', 'installed: what is on disk');
    await page.waitForSelector('[data-lm-here]', {timeout: 120000});     // timed once its files are in place
    has(await text(page, '[data-lm-here]'), 'on this computer', 'a page of a book, measured on this computer');
    // c
    if (LLAMA) {
      // a light model that has just arrived sets Parseh asking a writing model again by itself: that first
      await until(async () => ((await writing()).job || {}).state !== 'running', 'the writing model is idle', {ms: EARN_MS});
      await open();
      if (!(await page.$(`[data-wm-inuse="${SIZE}"]`))) {
        has(await text(page, `[data-wm-credit="${SIZE}"]`), 'licence', 'the size names its makers and licence before its button');
        await page.click(`[data-wm-get="${SIZE}"]`);
        if (STOPAT) {
          // g: stopped part way, the server restarted, then Install goes on from what arrived
          await until(async () => ((await writing()).job || {}).done >= STOPAT, `${STOPAT / 1e6} MB arrived`, {ms: 1800000});
          await page.click('#wm-stop');
          await until(async () => ((await writing()).job || {}).state === 'stopped', 'Stop stops the download', {ms: 60000});
          await h.stop();
          h = await startHarness(args);
          url = `http://127.0.0.1:${h.info.port}`;
        }
        if (STOPAT) {
          await open();
          const kept = ((await writing()).part || {})[SIZE] || 0;
          assert(kept >= STOPAT, `what arrived is kept over a restart (${kept} bytes)`);
          has(await text(page, `[data-wm-get="${SIZE}"]`), 'Go on: ', 'the button says the install goes on');
          has(await text(page, `[data-wm-get="${SIZE}"]`), 'fetched', 'and how much was fetched');
          await shot(page, 'g-go-on-1280-light');
          await page.click(`[data-wm-get="${SIZE}"]`);
          const first = await until(async () => { const j = (await writing()).job || {}; return j.state === 'running' && j.total ? j : false; },
                                    'the download starts again', {ms: 60000});
          assert(first.done >= kept, `it goes on from ${kept} bytes, not from 0 (first reading ${first.done})`);
        }
        await until(async () => /Fetching|Asking/.test(await text(page, '[data-wm]')), 'the writing model is fetched, then asked', {ms: 60000});
        await shot(page, 'c-earning-1280-light');
      } else {
        await page.click('#wm-again');
        await until(async () => /Asking/.test(await text(page, '[data-wm]')), 'asked again', {ms: 60000});
        await shot(page, 'c-asked-again-1280-light');
      }
      await page.waitForSelector('#wm-again', {timeout: EARN_MS});
      const w = await text(page, '[data-wm]');
      console.log('   ', w.replace(/\s+/g, ' ').slice(0, 900));
      assert(await page.$('[data-wm-earned]') || /nothing: no language/.test(w), 'what it earned is said, per language');
      assert(!/\d+ %|\d+ of \d+ right/.test(w), 'no score on the page (the reasons stay in writing.json)');
      assert(await page.$(`[data-wm-inuse="${SIZE}"]`), 'the size in use says so, with no button');
    }
    // h
    if (LLAMA && OWN) {
      await open();
      await page.fill('#wm-path', OWN);
      await page.click('#wm-own');
      await until(async () => /Asking|Trying/.test(await text(page, '[data-wm]')), 'your own file is asked its questions', {ms: 60000});
      await page.waitForSelector('[data-wm-state="installed"]', {timeout: EARN_MS});
      await page.waitForSelector('#wm-again', {timeout: EARN_MS});
      has(await text(page, '[data-wm-state="installed"]'), 'your own file', 'the page says the model in use is your own file');
      const w = await text(page, '[data-wm]');
      console.log('   ', w.replace(/\s+/g, ' ').slice(0, 900));
      assert(await page.$('[data-wm-earned]') || /nothing: no language/.test(w), 'what your own file earned is said');
      assert(!/\d+ %|\d+ of \d+ right/.test(w), 'no score on the page');
      await shot(page, 'h-own-1280-light');
    }
    // e
    for (const m of ['browser', 'phone']) {
      await context.addCookies([{name: 'parseh_mode', value: m, url}]);
      for (const scheme of ['light', 'dark']) {
        await page.emulateMedia({colorScheme: scheme});
        for (const w of [1280, 390]) {
          await page.setViewportSize({width: w, height: 800});
          await open();
          const wide = await page.evaluate(() => ({doc: document.documentElement.scrollWidth, win: innerWidth}));
          assert(wide.doc <= wide.win, `${m} ${w} ${scheme}: no sideways scroll (${wide.doc} > ${wide.win}?)`);
          await shot(page, `e-${m}-${w}-${scheme}`);
        }
      }
    }
    await context.addCookies([{name: 'parseh_mode', value: 'browser', url}]);
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 1280, height: 900});
    eq(errors.join(' | '), '', 'no script error');
  } finally {
    await context.close();
    await h.stop();
  }
}

async function device() {
  console.log('# as another device let in');
  const h = await startHarness([KEEP, '--as-phone'].concat(LLAMA ? ['--llama', LLAMA] : []));
  const url = `http://127.0.0.1:${h.info.port}`;
  const context = await browser.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true});
  const page = await context.newPage();
  try {
    await page.goto(url + '/settings/sentence-model/');
    await page.waitForSelector('#sm section');
    assert(await page.$eval('#wm-own', b => b.disabled), 'Try it is off on another device');
    await shot(page, 'd-device-own-refused');
    const r = await page.evaluate(async () => {
      const x = await fetch('/settings/api/sentence-model/get', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                                body: JSON.stringify({model: 'writing', path: '/etc/hostname'})});
      return [x.status, await x.text()];
    });
    eq(r[0], 403, 'the route refuses a file of one\'s own from another device');
    has(r[1], 'computer', 'the refusal says where it can be done');
  } finally {
    await context.close();
    await h.stop();
  }
}

async function remove() {
  console.log('# remove');
  const h = await startHarness([KEEP].concat(STT ? ['--stt', STT] : [], LLAMA ? ['--llama', LLAMA] : []));
  const url = `http://127.0.0.1:${h.info.port}`;
  const context = await browser.newContext({viewport: {width: 1280, height: 900}});
  const page = await context.newPage();
  try {
    await page.goto(url + '/settings/sentence-model/');
    await page.waitForSelector('[data-lm-state="installed"]');
    if (await page.$('[data-wm-state="installed"]')) {
      const file = JSON.parse(await Deno.readTextFile(KEEP + '/glossmodel/writing.json')).path;
      await page.click('#wm-ask');
      await page.waitForSelector('#wm-remove');
      has(await text(page, '[data-wm]'), 'Remove the model?', 'the writing model\'s Remove asks first');
      await page.click('#wm-remove');
      await until(async () => !(await page.$('[data-wm-state="installed"]')), 'the writing model is gone from the page', {ms: 30000});
      let there = true;
      try { await Deno.stat(file); } catch (_) { there = false; }
      assert(!there, 'and its file from the disk');
      await shot(page, 'f-writing-removed-1280-light');
    }
    await page.click('#lm-ask');
    has(await text(page, '[data-lm] .ask'), 'Remove the light sentence model?', 'Remove asks first');
    await page.click('#lm-keep');
    await page.waitForSelector('#lm-ask');
    await page.click('#lm-ask');
    await page.click('#lm-remove');
    await page.waitForSelector('[data-lm-state="absent"]');
    assert(true, 'removed');
  } finally {
    await context.close();
    await h.stop();
  }
}

try {
  await computer();
  await device();
  if (MINE || Deno.env.get('REMOVE')) await remove();
} finally {
  await browser.close();
  if (MINE) await Deno.remove(MINE, {recursive: true}).catch(() => {});
}
done();
