// SPDX-License-Identifier: GPL-3.0-or-later
// Browser test of Settings -> Sentence model (a0.8.5), against Parseh's REAL handler, page and routes on a temporary
// tree (tests/sentmodel_harness.py), the download made up and served on 127.0.0.1 (tests/sentmodelfake.py):
//   a) the hub's door says "not installed"; the phone form hides it, and the row of doors too
//   b) not installed: the download's and the disk's sizes, the licences, then one Install that names the size
//   c) Install shows its bar and its line, and Stop; Stop keeps what arrived and the button says Go on
//   d) Go on asks the server for the rest only (a Range), ends installed, and the hub's door says so
//   e) a failure is said in a sentence a person can act on, and Go on then works
//   f) Remove asks first, then takes the folder; the page says not installed
//   g) 1280 and 390, light and dark, the computer's layout and the phone form: no sideways scroll; SHOTS=<dir> pictures
//   h) as another device let in: the same page, the same buttons, a finger's target on a touch screen
//   i) the app mode (tests/lib/applaunch.mjs): the device's own Settings say nothing of it, the computer's page is not
//      on the device, and the install route refuses
// REAL=<folder> instead drives the REAL download of PyTorch and LaBSE into that folder: Install, Stop, Go on, Remove,
// Install again, and leaves it there.
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/sentmodel_door.mjs
import {chromium} from 'npm:playwright-core@1.52.0';

const root = await Deno.realPath(new URL('..', import.meta.url));
const python = Deno.env.get('PARSEH_PYTHON') || 'python3';
const REAL = Deno.env.get('REAL') || '';
const SHOTS = Deno.env.get('SHOTS') || '';
const NOAPP = Deno.env.get('NOAPP') || '';
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => assert(a === b, `${m} (got ${JSON.stringify(a)}, want ${JSON.stringify(b)})`);
const has = (t, p, m) => assert(String(t).includes(p), `${m} (wanted ${JSON.stringify(p)} in ${JSON.stringify(String(t).slice(0, 300))})`);
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, what, ms = 30000) {
  const end = Date.now() + ms;
  for (;;) {
    let v;
    try { v = await fn(); } catch (_) { v = false; }
    if (v) return v;
    if (Date.now() > end) throw Error('FAIL: timed out: ' + what);
    await sleep(60);
  }
}

async function startHarness(args) {
  const proc = new Deno.Command(python, {args: [root + '/tests/sentmodel_harness.py', ...args], cwd: root,
    stdin: 'piped', stdout: 'piped', stderr: 'piped'}).spawn();
  const log = [];
  (async () => {
    const r = proc.stderr.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; log.push(value); }
  })();
  const lines = [], waiting = [];
  let buf = '';
  const reader = proc.stdout.pipeThrough(new TextDecoderStream()).getReader();
  (async () => {
    for (;;) {
      const {value, done} = await reader.read();
      if (done) break;
      buf += value;
      let at;
      while ((at = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, at); buf = buf.slice(at + 1);
        if (waiting.length) waiting.shift()(line); else lines.push(line);
      }
    }
  })();
  const next = () => new Promise(res => { if (lines.length) res(lines.shift()); else waiting.push(res); });
  const ready = await Promise.race([next(), sleep(60000).then(() => 'TIMEOUT')]);
  if (!ready.startsWith('READY ')) throw Error('harness did not start: ' + ready + '\n' + log.join(''));
  const writer = proc.stdin.getWriter();
  const enc = new TextEncoder();
  const send = async cmd => {
    await writer.write(enc.encode(JSON.stringify(cmd) + '\n'));
    const got = await next();
    if (!got.startsWith('OK')) throw Error('harness: ' + got);
    return got.length > 3 ? JSON.parse(got.slice(3)) : null;
  };
  return {proc, info: JSON.parse(ready.slice(6)), send, log,
          stop: async () => { try { proc.kill('SIGTERM'); } catch (_) {} await proc.status; }};
}

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
const text = (page, sel) => page.$eval(sel, e => e.innerText);
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
async function mode(context, url, m) {
  await context.addCookies([{name: 'parseh_mode', value: m, url}]);
}
const button = page => page.$eval('#sm-get', e => e.innerText).catch(() => '');

async function fake(phone) {
  console.log(phone ? '# as another device let in' : '# from the computer');
  const h = await startHarness(phone ? ['--as-phone'] : []);
  const url = `http://127.0.0.1:${h.info.port}`;
  const context = await browser.newContext({viewport: {width: 1280, height: 900}});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  const open = async () => { await page.goto(url + '/settings/sentence-model/'); await page.waitForSelector('#sm section'); };
  const tag = phone ? 'device-' : '';
  try {
    // a
    await page.goto(url + '/settings/');
    const door = 'a.door[href="/settings/sentence-model/"]';
    has(await text(page, door), 'Models', 'the hub has the door (a0.8.7: Models, the light and writing models beside LaBSE)');
    has(await text(page, door), 'none installed', 'the door says nothing is installed (a0.8.7: one door, three models)');
    await mode(context, url, 'mobile');
    await page.reload();
    eq(await page.$eval(door, e => getComputedStyle(e).display), 'none', 'the phone form hides the door');
    await open();
    eq(await page.$eval('.sdoors a[href="/settings/sentence-model/"]', e => getComputedStyle(e).display), 'none',
       'the phone form hides it in the row of doors');
    await mode(context, url, 'browser');
    // b
    await open();
    await page.waitForSelector('[data-sm-state="absent"]');
    has(await text(page, '[data-sm-download]'), 'PyTorch and transformers', 'the download is said, in its two parts');
    has(await text(page, '[data-sm-kept]'), 'MB', 'the size kept on disk is said');
    const credit = await text(page, '[data-sm-credit]');
    for (const w of ['Apache-2.0', 'PyTorch', 'BSD-3-Clause', 'transformers', 'no part of the model'])
      has(credit, w, 'the licences before any button: ' + w);
    has(await button(page), 'Install', 'one Install');
    has(await button(page), 'to fetch', 'Install names what it fetches');
    await shot(page, tag + 'b-not-installed');
    // c
    await h.send({cmd: 'requests'});
    await page.click('#sm-get');
    await page.waitForSelector('#sm-stop');
    await page.waitForSelector('.sm .bar[role="progressbar"]');
    await until(async () => (await text(page, '[data-sm-getting]')).includes('Fetching the model'), 'the line names the model');
    await until(async () => Number(await page.$eval('.sm .bar', e => e.getAttribute('aria-valuenow') || 0)) > 0, 'the bar moves');
    await shot(page, tag + 'c-installing');
    await page.click('#sm-stop');
    await page.waitForSelector('[data-sm-stopped]');
    has(await text(page, '[data-sm-stopped]'), 'What arrived is kept', 'Stop says what is kept');
    has(await button(page), 'Go on', 'the button says Go on');
    await shot(page, tag + 'c-stopped');
    // d
    await h.send({cmd: 'requests'});
    await page.click('#sm-get');
    await page.waitForSelector('[data-sm-state="installed"]', {timeout: 60000});
    const asked = await h.send({cmd: 'requests'});
    const big = asked.filter(r => r[0] === '/m/model.safetensors');
    assert(big.length === 1 && /^bytes=[1-9]/.test(big[0][1] || ''), 'Go on asked for the rest only: ' + JSON.stringify(big));
    eq(asked.filter(r => r[0].startsWith('/w/')).length, 0, 'the program is not fetched again');
    has(await text(page, '[data-sm-kept]'), 'MB', 'installed: what is on disk');
    await shot(page, tag + 'd-installed');
    await page.goto(url + '/settings/');
    has(await text(page, door), 'installed', 'the door says it is installed');
    // e
    await h.send({cmd: 'drop', file: 'model.safetensors'});
    await h.send({cmd: 'fail', status: 503});
    await open();
    await page.waitForSelector('[data-sm-state="absent"]');
    await page.click('#sm-get');
    await page.waitForSelector('[data-sm-failed]', {timeout: 60000});
    const failed = await text(page, '[data-sm-failed]');
    has(failed, '503', 'the failure says what the server answered');
    has(failed, 'Go on', 'and what to do');
    assert(!/Traceback|Error:/.test(failed), 'in words, not a trace');
    await shot(page, tag + 'e-failed');
    await h.send({cmd: 'fail', status: 0});
    await page.click('#sm-get');
    await page.waitForSelector('[data-sm-state="installed"]', {timeout: 60000});
    assert(true, 'Go on after the failure installs it');
    // f
    await page.click('#sm-ask');
    has(await text(page, '.sm .ask'), 'Remove the sentence model?', 'Remove asks first');
    await shot(page, tag + 'f-remove-asked');
    await page.click('#sm-keep');
    await page.waitForSelector('[data-sm-state="installed"]');
    await page.click('#sm-ask');
    await page.click('#sm-remove');
    await page.waitForSelector('[data-sm-state="absent"]');
    eq(await page.evaluate(() => document.getElementById('sm-say').innerText), '', 'nothing went wrong');
    has(await button(page), 'Install', 'removed: Install again');
    // g
    for (const m of ['browser', 'mobile']) for (const w of [1280, 390]) for (const scheme of ['light', 'dark']) {
      await mode(context, url, m);
      await page.emulateMedia({colorScheme: scheme});
      await page.setViewportSize({width: w, height: 800});
      await open();
      const wide = await page.evaluate(() => ({doc: document.documentElement.scrollWidth, win: innerWidth,
        over: [...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).length}));
      assert(wide.doc <= wide.win, `${m} ${w} ${scheme}: no sideways scroll`);
      eq(wide.over, 0, `${m} ${w} ${scheme}: nothing wider than the screen`);
      await shot(page, `${tag}g-${m}-${w}-${scheme}`);
    }
    await mode(context, url, 'browser');
    await page.emulateMedia({colorScheme: 'light'});
    await page.setViewportSize({width: 1280, height: 900});
    // h
    if (phone) {
      await open();
      // a0.8.7: the door also names a writing model's file of one's own, which only the computer may (glossmodel.own)
      has(await text(page, '.whomay'), 'some controls changed on the computer only', 'a device let in may install it, but not a file of its own');
      const touch = await browser.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true});
      const tp = await touch.newPage();
      await tp.goto(url + '/settings/sentence-model/');
      await tp.waitForSelector('#sm-get');
      const small = await tp.evaluate(() => [...document.querySelectorAll('#sm button')]
        .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height < 43.5; })
        .map(e => (e.textContent || '').trim().slice(0, 24) + ' ' + Math.round(e.getBoundingClientRect().height)));
      eq(small.join(' | '), '', 'touch, 390: every button 44 px at least');
      await touch.close();
    }
    eq(errors.join(' | '), '', 'no script error');
  } finally {
    await context.close();
    await h.stop();
  }
}

async function app() {
  console.log('# the app mode');
  const {startDevice} = await import('./lib/applaunch.mjs');
  const dev = await startDevice({form: 'phone', headless: true});
  try {
    const page = dev.page;
    await page.goto(dev.base + '/m/settings/');
    await sleep(800);
    assert(!/sentence model|LaBSE/i.test(await page.evaluate(() => document.body.innerText)),
           'the app\'s own Settings say nothing of the model');
    const r = await page.goto(dev.base + '/settings/sentence-model/');
    eq(r.status(), 404, 'the computer\'s page is not on the device');
    has(await page.evaluate(() => document.body.innerText), 'Not on this device', 'and says so');
    eq(await page.$('#sm-get'), null, 'no button');
    const refused = await page.evaluate(async () => {
      const r = await fetch('/settings/api/sentence-model/get', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
      return r.status;
    });
    assert(refused >= 400, 'the install route refuses on a device (' + refused + ')');
    if (SHOTS) await dev.shots(SHOTS, 'app-page');
  } finally {
    await dev.close();
  }
}

async function real(folder) {
  console.log('# the real download, into', folder);
  const h = await startHarness(['--real', folder]);
  const url = `http://127.0.0.1:${h.info.port}`;
  const context = await browser.newContext({viewport: {width: 1280, height: 900}});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  const open = async () => { await page.goto(url + '/settings/sentence-model/'); await page.waitForSelector('#sm section'); };
  const t = () => new Date().toISOString().slice(11, 19);
  try {
    await open();
    if (await page.$('[data-sm-state="installed"]')) { await page.click('#sm-ask'); await page.click('#sm-remove'); }
    await page.waitForSelector('[data-sm-state="absent"]');
    console.log(t(), 'before:', await text(page, '.sm .facts'));
    await shot(page, 'real-a-before');
    let t0 = Date.now();
    await page.click('#sm-get');
    await until(async () => (await text(page, '[data-sm-getting]')).includes('Fetching the model'), 'the model is being fetched', 600000);
    await until(async () => Number(await page.$eval('.sm .bar', e => e.getAttribute('aria-valuenow') || 0)) >= 40, '40 %', 600000);
    console.log(t(), 'at', await text(page, '[data-sm-getting]'));
    await shot(page, 'real-b-installing');
    await page.click('#sm-stop');
    await page.waitForSelector('[data-sm-stopped]');
    console.log(t(), 'stopped:', await button(page));
    await shot(page, 'real-c-stopped');
    await page.reload();
    await page.waitForSelector('#sm-get');
    has(await button(page), 'Go on', 'a reload still offers Go on');
    await page.click('#sm-get');
    await page.waitForSelector('[data-sm-state="installed"]', {timeout: 1800000});
    console.log(t(), `installed in ${Math.round((Date.now() - t0) / 1000)} s with the stop:`, await text(page, '.sm .facts'));
    await shot(page, 'real-d-installed');
    await page.click('#sm-ask');
    await page.click('#sm-remove');
    await page.waitForSelector('[data-sm-state="absent"]');
    console.log(t(), 'removed:', await text(page, '[data-sm-download]'));
    t0 = Date.now();
    await page.click('#sm-get');
    await page.waitForSelector('[data-sm-state="installed"]', {timeout: 1800000});
    console.log(t(), `installed again in ${Math.round((Date.now() - t0) / 1000)} s:`, await text(page, '.sm .facts'));
    await shot(page, 'real-e-installed-again');
    eq(errors.join(' | '), '', 'no script error');
  } finally {
    await context.close();
    await h.stop();
  }
}

try {
  if (REAL) await real(REAL);
  else { await fake(false); await fake(true); if (!NOAPP) await app(); }
  console.log(`sentmodel_door: ${passed} checks passed`);
} catch (e) {
  console.error(e);
  Deno.exitCode = 1;
} finally {
  await browser.close();
}
