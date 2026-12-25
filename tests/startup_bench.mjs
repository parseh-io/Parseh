// SPDX-License-Identifier: GPL-3.0-or-later
// Measures process launch to a drawn hub and document TTFB on each real surface, with equally sized shelves.
import {chromium} from 'npm:playwright-core@1.52.0';
import {startDevice, freePort, PY} from './lib/applaunch.mjs';
const run = await Deno.makeTempDir();
const seed = run + '/seed';
const built = await new Deno.Command(PY, {args: ['tests/startup_bench.py', seed]}).output();
if (!built.success) throw Error(new TextDecoder().decode(built.stderr));
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
let dev, computer;
try {
  let started;
  dev = await startDevice({browser, tree: 'copy:' + seed, run: run + '/launcher', log(line) {
    if (line.startsWith('starting the device')) started = performance.now();
  }});
  async function measure(page, base, surfaces, begin) {
    for (const [name, path, visible] of surfaces) {
      let first, times = [];
      for (let i = 0; i < 3; i++) {
        let release, request, before;
        const hub = name.endsWith('hub'), books = name.endsWith('books');
        const countRoute = hub ? '**/__hub/counts' : '**/books/__glossing';
        const door = page.locator(visible).first();
        if (i === 0 && (hub || books)) {
          const gate = new Promise(resolve => release = resolve);
          request = async route => { await gate; await route.continue(); };
          await page.route(countRoute, request);
        }
        await page.goto(base + path, {waitUntil: 'domcontentloaded'});
        await page.locator(visible).first().waitFor({state: 'visible'});
        first ??= Math.round(performance.now() - begin);
        if (release) {
          // The device kit replaces the shelf heading and arranges its cards.
          // Let that independent work settle while the counts are still held.
          await page.waitForLoadState('load');
          if (name === 'device books') await page.locator('html.app-shelf .m-shelf.app-blocks').waitFor();
          await page.evaluate(async () => {
            await document.fonts.ready;
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          });
          before = await door.boundingBox();
          release();
        }
        if (hub) {
          for (const [key, label] of [['books','books'],['videos','videos'],['docs','documents'],['decks','decks']]) {
            await page.waitForFunction(([k, text]) => [...document.querySelectorAll('[data-count-kind="' + k + '"]')]
              .some(el => el.textContent === text), [key, '50 ' + label]);
          }
        }
        if (request) {
          if (books) {
            await page.waitForFunction(() => document.querySelector('[data-reader-tags] .tag:not([data-count-placeholder])') ||
              (!document.documentElement.classList.contains('awaiting-glosses') &&
               document.querySelector('a.book[data-lang] [data-glossed]:not([hidden])')));
          }
          const after = await door.boundingBox();
          console.log(name, 'first door before/after counts', before.y, after.y, before.height, after.height);
          if (Math.abs(after.y - before.y) > 1 || Math.abs(after.height - before.height) > 1) {
            const sizes = await door.evaluate(el => [...el.parentElement.children].slice(0, 4).map(card => {
              const tags = card.querySelector('.tags, .m-tags');
              return tags ? [tags.innerText, tags.clientWidth, tags.clientHeight] : [];
            }));
            throw Error(name + ' moved when its counts arrived: ' + JSON.stringify(sizes));
          }
          await page.unroute(countRoute, request);
        }
        times.push(await page.evaluate(() => Math.round(performance.getEntriesByType('navigation')[0].responseStart)));
      }
      console.log(name, 'TTFB ms', times.join(', '), ...(name.endsWith('hub') ? ['launch to first doors ms', first] : []));
    }
  }
  const denied = await fetch(dev.base + '/__ready');
  if (denied.status !== 403) throw Error('Device readiness answered without its launch key: ' + denied.status);
  const ready = await fetch(dev.base + '/__ready', {headers: {Cookie:'parseh_app_key=' + dev.key}});
  if (!(await ready.json()).ok) throw Error('Device readiness did not answer');
  await measure(dev.page, dev.base, [['device hub','/','.m-door'],['device books','/m/books/','.m-book'],
    ['device videos','/m/videos/','.m-book']], started);
  const port = freePort(), base = 'http://127.0.0.1:' + port;
  const page = await dev.browser.newPage({viewport: {width: 1280, height: 880}});
  started = performance.now();
  computer = new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'serve', seed, String(port)],
    stdout: 'null', stderr: 'inherit'}).spawn();
  for (;;) {
    try { const r = await fetch(base + '/'); await r.body.cancel(); if (r.ok) break; } catch (_) {}
    if (performance.now() - started > 30000) throw Error('Computer did not start');
    await new Promise(r => setTimeout(r, 30));
  }
  await measure(page, base, [['desktop hub','/','.hub-browser .door'],['desktop books','/books/','a.book[data-lang]'],
    ['desktop videos','/youtube/','a']], started);
} finally {
  if (computer) { computer.kill(); await computer.status; }
  if (dev) await dev.close();
  await browser.close();
  await Deno.remove(run, {recursive: true});
}
