// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUR BOOKS AND VIDEOS IN A DECK, WITH NO BUILD (a0.8.11; docs/words.md "Your books and videos beside a pack").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode, with no dictionary, and a COMPUTER beside it,
   paired.  Both have the same Italian-English pack in its published form, joined (tests/words_own_harness.py).

     1  the device: a glossed video is there when it starts: its sentences are in the deck with nothing pressed;
     2  a meaning saved in the player's page on the device: asked in the next session by the new meaning, its ⓘ names the
        video, and the pack was not touched;
     3  the sync takes the video to the computer: in the computer's deck too, with nothing pressed there;
     4  the video taken off the shelf on the device: its sentences are gone from the deck;
     5  twelve long videos: their reading is work in /__work; the server killed in the middle of it and started again reads
        what was left.

     deno run --allow-all tests/app_words_own.mjs */
import { syncNow } from './lib/kitrest.mjs';
import { startDevice } from './lib/applaunch.mjs';
import { assert, eq, until, done } from './lib/check.mjs';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', SHOTS = Deno.env.get('SHOTS') || '';
async function py(...args) {
  const out = await new Deno.Command(PY, {args: ['tests/words_own_harness.py', ...args], stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return JSON.parse(new TextDecoder().decode(out.stdout).trim().split('\n').pop());
}
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', keep: !!Deno.env.get('KEEP_RUN')});
const PT = dev.run + '/partner', DT = dev.tree, PACK = '/corpus/it-en.words.db';
const own = root => py('refs', root + '/corpus');
const of = (r, id) => r.sents.filter(x => x[1].startsWith('chunk:' + id + ':'));
const stamp = async root => { const s = await Deno.stat(root + PACK); return [s.mtime.getTime(), s.size]; };
try {
  await py('pack', PT + PACK);
  await Deno.copyFile(PT + PACK, DT + PACK);
  await py('video', DT + '/root/youtube/videos', 'vnew', 'Un film nuovo');
  const packs = [await stamp(DT), await stamp(PT)];
  assert((await dev.pair()).body.ok, 'paired the device with the computer');

  console.log('1 a video on the device is in the deck by itself');
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  const open = async to => {
    await dev.open(to);
    await page.waitForFunction(() => document.readyState === 'complete' && !document.querySelector('[data-last-known]'), null, {timeout: 30000});
  };
  await dev.killBySystem();                     // started again, with the pack and the video there
  await open('/words/it-en/');
  let t0 = Date.now();
  await until(async () => of(await own(DT), 'vnew').length, 'the video is read', {ms: 30000});
  const first = await own(DT);
  console.log('  after', Date.now() - t0, 'ms', JSON.stringify(of(first, 'vnew')));
  assert(of(first, 'vnew').some(x => x[0] === 'cane' && x[2] === 'dog'), 'its sentence of cane, sorted to "dog"');
  eq(first.lacks.filter(w => w === 'volpe'), ['volpe'], 'and volpe is a word the deck does not have');

  console.log('2 a meaning saved in the video');
  await open('/m/videos/');
  const save = (segment, en) => page.evaluate(async ([segment, en]) => (await fetch('/youtube/api/edit', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: 'vnew', segment, chunk: 0, fields: {en}})})).json(), [segment, en]);
  t0 = Date.now();
  assert((await save(1, 'A fox watches from afar.')).ok, 'the meaning is saved');
  await until(async () => of(await own(DT), 'vnew').some(x => x[0] === 'gatto' && x[2] === ''), 'the gloss names no cat any more: unsorted', {ms: 30000});
  console.log('  after', Date.now() - t0, 'ms');
  assert((await save(1, 'A fox watches the cat from afar, slowly.')).ok, 'and saved again');
  await until(async () => of(await own(DT), 'vnew').some(x => x[0] === 'gatto' && x[2] === 'cat'), 'sorted to "cat" again', {ms: 30000});
  await open('/words/it-en/study?topic=video%3Avnew&only=1');
  await page.waitForSelector('#study-stage .exercise', {timeout: 30000});
  const seen = (await page.textContent('#study-stage')).replace(/\s+/g, ' ').trim();
  console.log('  asked:', JSON.stringify(seen.slice(0, 400)));
  assert(/mangia la pasta|Una volpe guarda/.test(seen), 'the session asks the video\'s sentence');
  // (the ⓘ opens once the exercise is answered, or its answer shown)
  const way = page.locator('#study-stage .ex-option:visible, #btn-show:visible').first();
  await way.waitFor({timeout: 15000});
  await way.tap();
  const checkButton = page.locator('#btn-check:visible:enabled');
  if (await checkButton.count() || !await page.locator('#btn-origin:enabled').count()) await checkButton.tap({timeout: 15000});
  await page.waitForSelector('#btn-origin:enabled', {timeout: 15000});
  await page.locator('#btn-origin').tap();
  await page.waitForFunction(() => [...document.querySelectorAll('[role=dialog],.wd-sheet,.dk-sheet')].some(x => x.offsetParent && /Un film nuovo/.test(x.textContent)), null, {timeout: 10000});
  assert(true, 'its ⓘ names the video');
  if (SHOTS) await page.screenshot({path: SHOTS + '/own-origin.png'});

  console.log('2b a word the deck does not have, added from the list');
  await open('/words/it-en/');
  const count = '[data-shelf-topic="video:vnew"] [data-shelf-missing]';
  await page.locator('[data-wd-shelf] summary').tap();
  await page.locator(count).waitFor({timeout: 15000});
  const label = await page.textContent(count);
  await page.locator(count).tap();
  const line = page.locator('.wd-missing-row', {hasText: 'volpe'}).first();
  await line.waitFor({timeout: 15000});
  if (SHOTS) await page.screenshot({path: SHOTS + '/own-missing.png'});
  await line.locator('[data-missing-add]').tap();
  await page.locator('[data-own]').waitFor({timeout: 15000});
  eq([await page.inputValue('[data-add-q]'), await page.inputValue('[data-sent]')], ['volpe', 'Una volpe guarda il gatto da lontano.'], 'the form has the word, and the video\'s line as its sentence');
  await page.locator('[data-own]').fill('fox');
  await page.locator('[data-add-go]').tap();
  await page.waitForFunction(() => document.querySelector('.wd-missing-row') && ![...document.querySelectorAll('.wd-missing-row b')].some(b => b.textContent === 'volpe'), null, {timeout: 20000});
  if (SHOTS) await page.screenshot({path: SHOTS + '/own-added.png'});
  await open('/words/it-en/');
  if (!await page.locator('[data-wd-shelf][open]').count()) await page.locator('[data-wd-shelf] summary').tap();
  await page.locator(count).waitFor({timeout: 15000});
  const less = await page.textContent(count);
  eq(parseInt(less), parseInt(label) - 1, 'the list is one word shorter, and volpe is not in it');

  console.log('3 the sync takes it to the computer');
  const late = r => of(r, 'vnew').some(x => x[0] === 'gatto' && x[3].includes('at dawn'));
  await open('/m/videos/');
  assert((await save(1, 'A fox watches the cat from afar, at dawn.')).ok, 'one more meaning saved on the device');
  await syncNow(dev);
  t0 = Date.now();
  await until(async () => late(await own(PT)), 'the computer\'s deck has it', {ms: 60000});
  console.log('  after', Date.now() - t0, 'ms');

  console.log('4 the video taken off the shelf');
  await open('/m/videos/');
  const gone = await page.evaluate(async () => { const r = await fetch('/youtube/api/delete', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: 'vnew'})}); return [r.status, await r.text()]; });
  console.log('  ', JSON.stringify(gone).slice(0, 200));
  await until(async () => !of(await own(DT), 'vnew').length, 'its sentences are gone from the device\'s deck', {ms: 30000});
  eq([await stamp(DT), await stamp(PT)], packs, 'no pack was built or changed by any of it');

  console.log('5 the app ended by the system while it reads many videos');
  await open('/words/it-en/');
  await py('many', DT + '/root/youtube/videos', '12', '1500');
  const work = () => page.evaluate(async () => (await (await fetch('/__work')).text()));
  await dev.killBySystem();
  await open('/words/it-en/');
  await until(async () => /Reading your books and videos for the Italian deck/.test(await work()), 'the reading is work the shell sees (/__work)', {ms: 30000, every: 50});
  const taps = [], codes = [];
  for (let n = 0; n < 8; n++) {
    const t = Date.now();
    codes.push(await page.evaluate(async () => { const r = await fetch('/words/it-en/study'); await r.text(); return r.status; }));
    taps.push(Date.now() - t);
  }
  eq([...new Set(codes)], [200], 'the study page is answered meanwhile');
  console.log('  in ms:', taps.join(' '), '; still reading:', /Reading your books/.test(await work()));
  await dev.killBySystem();
  t0 = Date.now();
  await open('/words/it-en/');
  await until(async () => { const r = await own(DT); return r.whole && Array.from({length: 12}, (_, n) => 'many' + n).every(v => r.titles.includes('video:' + v)) && of(r, 'many0').length + of(r, 'many11').length > 0; },
    'started again, it reads what was left, with nothing pressed', {ms: 120000});
  await until(async () => !/Reading your books/.test(await work()), 'and then shows no work', {ms: 60000});
  console.log('  after', Date.now() - t0, 'ms');
  eq([...Deno.readDirSync(DT + '/corpus')].map(f => f.name).filter(f => /chunks\.db\.part/.test(f)), [], 'and nothing unfinished is left beside');
} finally {
  await dev.close();
}
done();
