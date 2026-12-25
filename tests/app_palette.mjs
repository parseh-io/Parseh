// SPDX-License-Identifier: GPL-3.0-or-later
// Sample the first drawable frame, before the page's asynchronous preferences can fix its colour.
import { startDevice, FORMS } from './lib/applaunch.mjs';
const dev = await startDevice({tree: 'seeded', partner: true});
const page = dev.page;
function check(value, message) { if (!value) throw Error(message); }
try {
  await page.emulateMedia({colorScheme: 'dark'});
  await page.addInitScript(() => {
    function sample() {
      if (!document.body || !document.body.children.length || !document.body.offsetHeight) {
        requestAnimationFrame(sample); return;
      }
      window.firstPalette = {body: getComputedStyle(document.body).backgroundColor,
        stored: localStorage.getItem('parseh_theme'), root: document.documentElement.dataset.theme};
    }
    requestAnimationFrame(sample);
  });
  const d = dev.seeded, deck = '/exercises/deck/english/' + d.decks.en.slug + '/';
  const urls = ['/', '/m/books/', '/m/videos/', '/studio/', '/exercises/', '/later/', '/licences/',
    '/m/settings/', ...['devices','jobs','holds','backups','reading','languages','prompts','about'].map(k => '/m/settings/' + k + '/'),
    ...['books','videos','docs','decks'].map(k => '/m/' + k + '/add/'), '/m/books/add/recording/',
    d.readers.fa, d.readers.ja, '/youtube/v/' + d.video + '/', '/studio/doc/' + d.docs[0].id,
    '/studio/doc/' + d.docs[0].id + '/edit', deck, deck + 'study', deck + 'cram', '/studio/prompt', '/guide/'];
  let count = 0;
  for (const form of Object.keys(FORMS)) {
    await dev.turn(form);
    for (const url of urls) {
      const resp = await page.goto(dev.base + url);
      check(resp.ok(), form + ' ' + url + ' HTTP ' + resp.status());
      await page.waitForFunction(() => window.firstPalette);
      const f = await page.evaluate(() => firstPalette);
      const row = form + ' ' + url + ' ' + JSON.stringify(f);
      console.log(row);
      check(f.stored === 'sepia' && f.root === 'sepia', row);
      check(['rgb(236, 229, 212)', 'rgb(248, 243, 230)', 'rgb(248, 242, 226)'].includes(f.body), row);
      count++;
    }
  }
  const pref = () => page.evaluate(async () => (await (await fetch('/__prefs')).json()).settings.parseh_theme?.v);
  check(await pref() === 'sepia', 'fresh preference on disk');
  await dev.open('/m/settings/languages/');
  await page.locator('[data-theme-set=dark]').tap();
  await page.waitForFunction(async () => (await (await fetch('/__prefs')).json()).settings.parseh_theme.v === 'dark');
  await dev.killBySystem();
  const fresh = await dev.newPage('phone');
  await fresh.goto(dev.base + '/');
  check(await fresh.evaluate(() => localStorage.getItem('parseh_theme') === 'dark' &&
    getComputedStyle(document.body).backgroundColor === 'rgb(23, 18, 20)'), 'New WebView honours the existing saved choice');
  await fresh.context().close();
  check(await pref() === 'dark', 'choice after restart');
  const pc = await dev.browser.newContext({ignoreHTTPSErrors: true});
  const desktop = await pc.newPage();
  for (const scheme of ['dark', 'light']) {
    await desktop.emulateMedia({colorScheme: scheme});
    await desktop.goto('http://localhost:' + dev.partnerPort + '/');
    const color = await desktop.evaluate(() => getComputedStyle(document.body).backgroundColor);
    check(color === (scheme === 'dark' ? 'rgb(23, 18, 20)' : 'rgb(243, 239, 241)'), 'Fresh computer ' + scheme + ': ' + color);
  }
  await dev.pair();
  await dev.devicePost("/settings/api/devices/sync-now", {});
  await desktop.waitForFunction(async () => (await (await fetch('/__prefs')).json()).settings.parseh_theme?.v === 'dark',
    null, {timeout: 120000});
  await pc.close();
  await page.locator('[data-theme-set=auto]').tap();
  await page.waitForFunction(async () => (await (await fetch('/__prefs')).json()).settings.parseh_theme.v === 'auto');
  await dev.restartServer();
  await dev.open('/');
  check((await page.evaluate(() => localStorage.getItem('parseh_theme'))) === 'auto', 'explicit follow-system survives restart');
  console.log(count + ' first frames, saved choice, sync and explicit follow-system passed');
} finally { await dev.close(); }
