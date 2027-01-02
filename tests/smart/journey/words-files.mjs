// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS CARRIED BY A FILE, BETWEEN TWO INSTALLS (a0.8.11, lib/wordskeep.js): a computer where somebody has studied, and a
   device with the same pack and nothing learned.  The files are really downloaded, saved and chosen, by the browser's way and
   by the app's, and what was learned is then what a session goes on from: there, and back on the computer. */
import { ROOT, PY } from '../../lib/applaunch.mjs';
import { startServer } from '../../lib/server.mjs';
import { journey } from '../journey.mjs';
import { answer } from '../../lib/words_answer.mjs';

async function py(...args) {
  const r = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr));
}
/* What tests/lib/words_answer.mjs asks of a page, over the page at rest. */
const hand = t => ({press: t.press, see: async (f, a) => { await t.rest(); return t.page.evaluate(f, a); }, count: s => t.page.locator(s).count(),
  shown: async s => { await t.rest(); return t.page.locator(s).first().isVisible(); }, fill: (s, v) => t.page.fill(s, v)});
const SHEET = '.wk-sheet', CARD = '[data-wk]';

journey('words: a backup and an export, from a computer to a device and back', {install: 'app', form: 'phone', device: async () => {
  const run = `${Deno.env.get('TMPDIR') || '/tmp'}/wf-${crypto.randomUUID().slice(0, 8)}`;
  await py('tests/words_list_harness.py', 'pack', run + '/device/corpus/it-en.words.db');
  return {tree: 'empty', limits: true, run};
}}, async t => {
  const {dev} = t, srv = await startServer({harness: 'tests/words_list_harness.py', build: ['build', '{tree}'], args: ['serve', '{tree}', '{port}'], ready: '/words/', ms: 90000});
  try {
    const desk = await (await dev.browser.newContext({viewport: {width: 1280, height: 800}, acceptDownloads: true})).newPage();
    const state = async (base, head = {}) => { const d = await (await fetch(base + '/words/api/state?code=it&gloss=en', {headers: head})).json(); return d.counts || d; };
    const KEY = {Cookie: 'parseh_app_key=' + dev.key}, next = async (base, head = {}) => { const r = await (await fetch(base + '/words/api/next', {method: 'POST', headers: {...head, 'Content-Type': 'application/json'}, body: JSON.stringify({code: 'it', gloss: 'en', filter: {}})})).json(); return [r.state, r.unit]; };
    const post = async (base, what, body, head = {}) => { const r = await fetch(base + '/words/api/' + what, {method: 'POST', headers: {...head, 'Content-Type': 'application/json'}, body: JSON.stringify({code: 'it', gloss: 'en', ...body})}); if (!r.ok) throw Error(what + ': ' + r.status + ' ' + await r.text()); return r.json(); };
    const choose = async (button, file) => { const c = desk.waitForEvent('filechooser'); await desk.click(button); await (await c).setFiles(file); };
    await post(srv.base, 'own-save', {src: 'Il cane dorme sulla banca del parco.', dst: 'The dog sleeps on the park bench.', words: [{at: 3, len: 4, meaning: 'dog', ties: [[4, 3]]}]});

    // the computer's browser downloads a backup; the device takes it in by the app's own chooser
    await desk.goto(srv.base + '/words/?all');
    const coming = desk.waitForEvent('download'); await desk.click('[data-wk-backup]');
    const d = await coming, file = dev.run + '/' + d.suggestedFilename();
    await d.saveAs(file);
    t.ok(/^parseh-words-backup-.*\.zip$/.test(d.suggestedFilename()), 'the computer: a backup is downloaded', d.suggestedFilename());
    const fresh = await state(dev.base, KEY), there = await state(srv.base), first = await next(srv.base);
    t.ok(JSON.stringify(fresh) !== JSON.stringify(there), 'the device: nothing is learned yet');
    await t.open('/words/?all');
    dev.queueFiles([file]);
    await t.press('[data-wk-put]'); await t.page.waitForSelector(SHEET + ' [data-wk-put-back]');
    await t.press('[data-wk-put-back]'); await t.page.waitForSelector(SHEET + ' [data-wk-done]');
    await t.press('[data-wk-done]'); await t.rest();
    t.eq(await state(dev.base, KEY), there, 'put back: its counts are the computer’s');
    t.eq(await next(dev.base, KEY), first, 'and a session goes on with the word the computer would ask');
    await t.open('/words/it-en/study');
    await t.until('an exercise on the device', async () => await t.page.evaluate(() => !!(window.ParsehWords && ParsehWords.study && ParsehWords.study.current())));
    const unit = await t.page.evaluate(() => ParsehWords.study.current().unit);
    t.eq(unit, first[1], 'it is the one on its screen');

    // it is studied there, and the device's own backup brings that back to the computer
    await answer(hand(t), true); await t.rest();
    const after = await state(dev.base, KEY), second = await next(dev.base, KEY);
    t.ok(second[1] !== first[1], 'answered there, the next word is another');
    await t.open('/words/?all'); await t.press('[data-wk-backup]');
    await t.until('the app has the file', async () => dev.notices.some(n => n.title === 'Saved' && /parseh-words-backup/.test(n.text)));
    const saved = [...Deno.readDirSync(dev.downloads)].map(e => e.name).find(n => /^parseh-words-backup/.test(n));
    await desk.goto(srv.base + '/words/?all');
    await choose('[data-wk-put]', dev.downloads + '/' + saved);
    await desk.click('[data-wk-put-back]'); await desk.click('[data-wk-done]');
    await desk.waitForSelector('.wk-saved', {state: 'attached'});
    t.eq([await state(srv.base), await next(srv.base)], [after, second], 'the computer goes on from what was answered on the device');

    // an export each way: the computer's sentence on the device, and a set of the device's on the computer
    await post(dev.base, 'set-make', {name: 'From the device'}, KEY).then(r => post(dev.base, 'set-put', {id: r.id, word: 'gatto'}, KEY));
    await t.open('/words/it-en/export'); await t.press('[data-wk-save]');
    await t.until('the app has the export', async () => dev.notices.some(n => /parseh-words-it-en-/.test(n.text)));
    const ex = [...Deno.readDirSync(dev.downloads)].map(e => e.name).find(n => /^parseh-words-it-en-/.test(n));
    await desk.goto(srv.base + '/words/it-en/');
    const was = await state(srv.base);
    await choose('[data-wk-take]', dev.downloads + '/' + ex);
    await desk.click('[data-wk-take-in]'); await desk.click('[data-wk-done]');
    await desk.waitForSelector(CARD + ' [data-wk-backup]');
    t.ok([...Deno.readDirSync(srv.tree + '/words/it-en/sets')].some(e => e.isFile && JSON.parse(Deno.readTextFileSync(srv.tree + '/words/it-en/sets/' + e.name)).name === 'From the device'), 'the device’s export is taken in on the computer');
    t.eq(await next(srv.base), second, 'and what the computer asks next is what it was', was);
  } finally { await srv.stop(); }
});
