// SPDX-License-Identifier: GPL-3.0-or-later
/* Android's published-release findings, exercised on the launcher's keyed server and touch page.
   Delay two real responses to reproduce the ordering of the system picker and the WebView resume. */
import {startDevice, ROOT} from './applaunch.mjs';

const dev = await startDevice({tree: 'seeded', headless: true});
const p = dev.page;
const results = [];
function check(label, ok, observed) {
  console.log((ok ? 'ok ' : 'FAIL ') + label, observed);
  results.push(ok);
}
async function holdResponse(pattern, method) {
  const ready = Promise.withResolvers(), resume = Promise.withResolvers();
  await p.route(pattern, async route => {
    if (route.request().method() !== method) return route.continue();
    const response = await route.fetch();
    ready.resolve();
    await resume.promise;
    await route.fulfill({response});
  });
  return {ready: ready.promise, release: () => resume.resolve()};
}
async function picker() {
  await dev.open('/m/docs/add/');
  await p.locator('[data-v=file]').tap();
  await p.locator('#choose-files').waitFor({state: 'visible'});
  await dev.background();
  const draft = await holdResponse('**/__drafts/add%3Adoc', 'GET');
  const upload = await holdResponse('**/studio/api/docs', 'POST');
  await dev.resume();
  await draft.ready;
  const path = dev.run + '/lesson.md';
  await Deno.writeTextFile(path, 'A lesson without a header');
  dev.queueFiles([path]);
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));
  await p.locator('#choose-files').tap();
  await upload.ready;
  console.log('during upload:', await p.locator('#files').innerText());
  const read = p.waitForResponse(r => r.request().method() === 'GET' && r.url().endsWith('/__drafts/add%3Adoc'));
  draft.release();
  await read;
  await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  const row = await p.locator('#files').innerText();
  upload.release();
  await p.locator('#files .dk-btn').first().waitFor({timeout: 2500}).catch(() => {});
  const after = await p.locator('#files').innerText();
  check('a picked Markdown file survives the draft read and can supply its header', row.includes('lesson.md') &&
        after.includes('Its header') && !errors.length, {after, errors});
  await p.unrouteAll({behavior: 'wait'});
}
async function inbox() {
  const sample = await Deno.readFile(ROOT + '/tests/fixtures/later-exchange/sample.parseh-later.json');
  for (const [name, data] of [['first', sample], ['second', sample], ['bad', new TextEncoder().encode('{}')]]) {
    await Deno.writeFile(dev.inbox + '/' + name + '.parseh-later.json', data);
    await dev.open('/later/');
    const result = await dev.devicePost('/__later/inbox');
    const row = result.body.files.find(r => r.name === name + '.parseh-later.json');
    const ok = name === 'bad' ? row?.error === 'not a Review later file' :
               row?.source?.name === 'Example Reader' && row[name === 'first' ? 'added' : 'ignored'] === 5;
    check(name + ' share receipt after opening Review later', ok, result.body);
  }
}
async function news(kind, path) {
  // Seed a completion old enough for the ordinary recent Activity indicator to have expired.
  await dev.open(path);
  if (kind === 'editor') {
    await p.locator('#src').fill('A draft I am still writing');
    await p.locator('#src').focus();
  }
  await dev.background();
  await dev.server.stop();
  const file = dev.tree + '/config/sync/jobs.json';
  await Deno.mkdir(dev.tree + '/config/sync', {recursive: true});
  const id = 'e'.repeat(24), at = Math.floor(Date.now() / 1000) - 120;
  const link = '/m/settings/jobs/';
  const thing = 'Drawing for ' + kind;
  await Deno.writeTextFile(file, JSON.stringify({asked: {[id]: {id, kind: 'latex-draw', state: 'done',
    at, asked_at: at, taken_by_name: 'Desk', title: thing, meta: {thing, link}, news: true, drops: []}}, doing: {}}));
  await dev.server.start();
  let linkedAtAck = false;
  await p.route('**/__jobs/news/seen', async route => {
    linkedAtAck = await p.locator('.dk-notice a').evaluateAll((links, t) =>
      links.some(a => a.innerText.includes(t) && a.getClientRects().length), thing);
    await route.continue();
  });
  const ack = p.waitForResponse(r => r.url().endsWith('/__jobs/news/seen') && r.ok(),
                                {timeout: 5000}).then(() => true, () => false);
  if (kind === 'fresh') await dev.open(path);
  await p.evaluate(() => { window.ParsehApp = {...ParsehApp, notify: async () => ({shown: false})}; });
  await dev.resume();
  await p.locator('.dk-notice').waitFor({timeout: 3000}).catch(() => {});
  const shown = await p.locator('.dk-notice').allInnerTexts();
  const href = await p.locator('.dk-notice a').evaluateAll(es => es.map(e => e.origin === location.origin && e.pathname + e.search + e.hash));
  await ack;
  await p.unroute('**/__jobs/news/seen');
  const unread = await p.evaluate(async () => (await (await fetch('/__jobs/news')).json()).news);
  check(kind + ' job result visible and linked before acknowledgment', shown.some(t => t.includes(thing)) &&
        href.includes(link) && linkedAtAck && !unread.length, {shown, href, linkedAtAck, unread});
  if (kind === 'editor') {
    check('editor kept its draft, selection and focus', new URL(p.url()).pathname === path &&
          await p.locator('#src').evaluate(e => e.value === 'A draft I am still writing' && e === document.activeElement),
          await p.locator('#src').inputValue());
  }
}
async function limitedBuild() {
  // Simulate a development APK built without the two optional wheels. Use the real intake and reader.
  const limited = dev.run + '/limited-build';
  await Deno.mkdir(limited);
  await Deno.writeTextFile(limited + '/sitecustomize.py',
    "import sys\nsys.modules.update(pillow_heif=None, spacy_pkuseg=None)\n");
  dev.server.env.PYTHONPATH = limited + (dev.server.env.PYTHONPATH ? ':' + dev.server.env.PYTHONPATH : '');
  await dev.server.stop();
  await dev.server.start();
  await dev.open('/studio/doc/' + dev.seeded.docs[0].id + '/edit');
  const picture = dev.run + '/portrait.heic';
  await Deno.writeFile(picture, Uint8Array.from([0, 0, 0, 16, ...new TextEncoder().encode('ftypheic0000')]));
  dev.queueFiles([picture]);
  await p.locator('#ae-more').tap();
  await p.locator('#ae-m-add').tap();
  await p.locator('#ae-a-picture').tap();
  const refusal = p.getByText(/portrait.heic:/).first();
  await refusal.waitFor({state: 'visible'});
  const words = await refusal.innerText();
  check('HEIC refusal gives an action available on this device', /Save the picture as a JPEG/.test(words) &&
        !words.includes('Settings'), words);
  await dev.open('/books/chinese/mini-zh/reader/');
  await p.locator('#am-edit').tap();
  await p.locator('main .pass .w[data-c]:visible').first().tap();
  await p.locator('.dk-pencil:visible').tap();
  await p.locator('.ws-whynot:visible').tap();
  const why = await p.locator('.ws-why:visible').innerText();
  check('Chinese reader explains manual word division in this app', why.includes('Chinese') &&
        why.includes('by hand') && !why.includes('Settings'), why);
}
try {
  await picker();
  await inbox();
  await news('retained', '/m/books/');
  await news('fresh', '/m/books/');
  await news('editor', '/studio/doc/' + dev.seeded.docs[0].id + '/edit');
  await limitedBuild();
} finally {
  await dev.close();
}
if (results.some(ok => !ok)) Deno.exit(1);
