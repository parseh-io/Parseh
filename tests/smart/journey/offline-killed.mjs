// SPDX-License-Identifier: GPL-3.0-or-later
/* DOWNLOADS CUT BY THE SYSTEM ENDING PARSEH on a device: what is on the disk when a program is killed, and that the next start asks for the
   rest only, are seen by a real kill alone.  The bytes come from a server of this journey's, which counts them.  The words of a row in every
   state are the pages' tests'. */
import { journey } from '../journey.mjs';
import { startDevice } from '../../lib/applaunch.mjs';

const SIZE = 6 << 20, RATE = 2 << 20;
const program = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";
journey('offline: two downloads on a device when the system ends Parseh', {install: {args: ['{port}'], ready: '/', program}}, async t => {
  const file = new Uint8Array(SIZE).map((_, i) => (i * 7 + (i >> 9)) % 251), asks = [];
  const site = Deno.serve({port: 0, hostname: '127.0.0.1', onListen() {}}, req => {
    const from = +((req.headers.get('range') || '').match(/^bytes=(\d+)-/) || [0, 0])[1], headers = {ETag: '"one"', 'Accept-Ranges': 'bytes', 'Content-Length': String(SIZE - from)};
    if (from) headers['Content-Range'] = `bytes ${from}-${SIZE - 1}/${SIZE}`;
    if (req.method === 'HEAD') return new Response(null, {headers});
    const ask = {name: new URL(req.url).pathname.slice(1), from}; asks.push(ask);
    let at = from;
    return new Response(new ReadableStream({async pull(c) {
      if (at >= SIZE) return c.close();
      await new Promise(r => setTimeout(r, 32768000 / RATE));
      c.enqueue(file.subarray(at, at += 32768));
    }}), {status: from ? 206 : 200, headers});
  });
  const env = {APPTEST_FAKE_READING: `http://127.0.0.1:${site.addr.port}`, APPTEST_FAKE_READING_SIZE: String(SIZE), APPTEST_REPORT_GRACE: '60'};
  for (const k in env) Deno.env.set(k, env[k]);
  let dev;
  try {
    dev = await startDevice({form: 'phone', tree: 'empty', headless: true, limits: false});
    const at = dev.run + '/device/fake-reading/', size = f => Deno.stat(at + f).then(s => s.size, () => 0);
    const ask = (path, body) => dev.page.evaluate(([path, body]) => fetch(path, {method: body ? 'POST' : 'GET', headers: {'Content-Type': 'application/json'}, body: body && JSON.stringify(body)}).then(async r => { const x = await r.text(); return x ? JSON.parse(x) : r.status; }), [path, body]);
    const rows = async () => { t.page = dev.page; return dev.page.evaluate(() => Object.fromEntries([...document.querySelectorAll('[data-tasks-left] [data-task]')].map(r => [/German/.test(r.querySelector('.ptask-what b').textContent) ? 'de' : 'fr',
      {id: r.dataset.task, state: r.dataset.taskState, say: r.querySelector('.ptask-say').textContent, offers: [...r.querySelectorAll('[data-task-do]')].map(b => b.textContent)}]))); };
    const press = async (id, what) => { const b = dev.page.locator(`[data-task="${id}"] [data-task-do="${what}"]`); await b.scrollIntoViewIfNeeded(); await b.tap(); };
    await dev.open('/m/settings/reading/');
    for (const code of ['de', 'fr']) await ask('/lookup/api/getdict', {code});
    await t.until('a third of both', async () => await size('de.bin.part') > SIZE / 3 && await size('fr.bin.part') > SIZE / 3);
    await dev.server.stop('SIGKILL');
    const de = await size('de.bin.part'), fr = await size('fr.bin.part');
    await dev.server.start();
    await dev.open('/m/settings/reading/');
    await ask('/__network', {metered: true});
    await t.until('both waiting for Wi-Fi', async () => { const r = await rows(); return r.de && r.fr && r.de.state === 'waiting' && r.fr.state === 'waiting'; });
    let r = await rows();
    t.has(r.de.say, /^Waiting for Wi-Fi — \d+ MB left$/, 'started again on mobile data: each waits, and says what is left');
    t.eq([r.de.offers, asks.length, await size('de.bin.part'), await ask('/__work/pending').then(p => [p.pending, p.needs_unmetered])], [['Go on over mobile data', 'Cancel'], 2, de, [2, true]], 'nothing is asked meanwhile, and Android is told to wake it on Wi-Fi');
    await press(r.fr.id, 'cancel');
    await t.until('the one cancelled gone', async () => !(await rows()).fr);
    await press(r.de.id, 'mobile');
    await t.until('the other whole', async () => await size('de.bin') === SIZE);
    const got = await Deno.readFile(at + 'de.bin');
    t.eq([got.every((x, i) => x === file[i]), asks.filter(a => a.name === 'de.bin').map(a => a.from)], [true, [0, de]], 'whole, byte for byte, the second ask from the very byte the kill left');
    t.eq([asks.filter(a => a.name === 'fr.bin').length, await size('fr.bin.part') <= fr, await size('fr.bin')], [1, true, 0], 'the one cancelled is not asked for again');
    await t.until('its row over', async () => ((await rows()).de || {}).state === 'done');
  } finally {
    for (const k in env) Deno.env.delete(k);
    if (dev) await dev.close();
    await site.shutdown();
  }
});
