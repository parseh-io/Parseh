// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS DOOR WITH A PAIRED COMPUTER: what that computer does for the device, and what the device does when it goes
   silent (stopped: it neither answers nor refuses).  Real installs, paired as a person pairs them. */
import { ROOT, PY } from '../../lib/applaunch.mjs';
import { startServer } from '../../lib/server.mjs';
import { journey } from '../journey.mjs';
import { answer } from '../../lib/words_answer.mjs';

const FIX = ROOT + '/tests/fixtures/translators', LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
async function py(...args) {
  const r = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr));
  return new TextDecoder().decode(r.stdout);
}
const folder = () => `${Deno.env.get('TMPDIR') || '/tmp'}/wj-${crypto.randomUUID().slice(0, 8)}`;
const there = f => Deno.stat(f).then(() => true, () => false);
const seen = (t, what, fn) => t.until(what, async () => await t.page.evaluate(fn));                // so in the page
const words = async (t, sel) => ((await t.page.locator(sel).first().innerText())).replace(/\s+/g, ' ');
const state = (t, pair = 'code=it&gloss=en') => t.get('/words/api/state?' + pair);
const change = (t, changes) => t.post('/words/api/settings', {code: 'it', gloss: 'en', changes});
async function paired(t) {
  const r = await t.dev.pair();
  t.eq([r.status, r.body.error || r.body.said || ''], [200, ''], 'the two are paired');
  return (await t.dev.partnerPost('/settings/api/devices/state')).body.this.name;
}
async function synced(post, t) {
  const last = async () => Object.values(((await post('/settings/api/devices/overview')).status || {}).partners || {})[0] || {}, was = (await last()).last_ok || 0;
  await post('/settings/api/devices/sync-now');
  await t.until('the sync at its end', async () => { const s = await last(); return s.state !== 'running' && (s.last_ok || 0) > was; });
}
const device = t => (route, body) => t.dev.devicePost(route, body).then(r => r.body);
async function files(dir, out = {}, at = '') {
  for await (const e of Deno.readDir(dir + at)) if (e.isDirectory) await files(dir, out, at + '/' + e.name); else out[at + '/' + e.name] = await Deno.readTextFile(dir + at + '/' + e.name);
  return Object.fromEntries(Object.entries(out).sort());
}

/* What tests/lib/words_answer.mjs asks of a page, over the page at rest. */
const hand = t => ({press: t.press, see: async (f, a) => { await t.rest(); return t.page.evaluate(f, a); }, count: s => t.page.locator(s).count(),
  shown: async s => { await t.rest(); return t.page.locator(s).first().isVisible(); }, fill: (s, v) => t.page.fill(s, v)});

/* An exercise with a sentence, answered wrong: what stands under the answer is there. */
const ALONE = ['build', 'whole', 'word', 'word_meaning', 'picture_word', 'picture_choice', 'picture_name', 'match', 'match_pictures'];
async function answered(t) {
  await t.open('/words/it-en/study');
  await seen(t, 'an exercise', () => !!(window.ParsehWords && ParsehWords.study && ParsehWords.study.current()));
  // a word that has no sentence is asked alone, whatever types are chosen: on to the next
  const now = () => t.page.evaluate(() => ParsehWords.study.current());
  let r = await now();
  for (let i = 0; i < 14 && !r.sentence_view; i++) { const was = r.unit; await t.press('#btn-skip'); await t.until('the next word', async () => (r = await now()) && r.unit !== was); }
  if (r.form === 5) await t.press('#study-stage .ex-option[data-correct="0"]');
  else if (r.form === 2) await t.page.fill('#study-stage .ex-typed-input', 'zzz');
  else await t.press('#study-stage .ex-blank[data-answer]').then(() => t.press('.ex-cloud [data-pick]')).catch(() => t.press('#study-stage .ex-bank .ex-item'));
  await t.press('#btn-check');
  await t.page.waitForSelector('[data-wd-live-go="here"]');
  return r;
}
journey('words: a sentence read by the paired computer, which then goes silent', {install: 'app', form: 'phone', device: async () => {
  const run = folder();
  await py('tests/words_after_harness.py', 'device', run + '/device');
  await Deno.mkdir(run + '/device/root/mt/pageline', {recursive: true});
  await Deno.writeTextFile(run + '/device/root/mt/pageline/it-en', 'made up\n');
  return {tree: 'empty', limits: true, partner: true, run, env: {PARSEH_TRANSLATORS: FIX + '/pageline.py'}, partnerEnv: {PARSEH_TRANSLATORS: FIX + '/fixedline.py'}};
}}, async t => {
  const {dev} = t, p = t.page, PC = await paired(t), GO = '[data-wd-live-go]:not([data-wd-live-go="here"])', line = p.locator('[data-wd-live-line]');
  await change(t, {direction: 'comprehension', types_off: ALONE});
  const r = await answered(t);
  await t.press(GO);
  await line.waitFor();
  t.eq(await line.locator('bdi').textContent(), LINE, 'the computer\'s line comes back through the job');
  t.eq(await line.locator('[data-wd-live-by]').textContent(), `Made by The made-up translator of the tests on ${PC}, when you asked.`, 'and says who made it, and where');
  let kept = '';
  await t.until('the job in the device\'s record', async () => /"kind": ?"translate"/.test(kept = await Deno.readTextFile(dev.tree + '/config/sync/jobs.json')));
  t.eq([kept.includes(r.sentence_view.text), kept.includes(LINE)], [false, false], 'the record of jobs keeps neither the sentence nor its reading');

  const set = await dev.partnerPost('/words/api/settings', {code: 'it', gloss: 'en', changes: {practice: 'recall'}});
  t.eq(set.status, 200, 'recall chosen on the computer');
  await synced(device(t), t);
  t.eq([(await state(t)).settings.practice, (await state(t, 'code=fa&gloss=en')).settings.practice], ['recall', 'door'], 'the sync brings it to the device, for that pair only');
  await change(t, {practice: 'door', direction: 'comprehension'});

  await answered(t);
  dev.partnerAway();
  try {
    await p.tap(GO);
    await p.waitForFunction(() => /did not answer/.test((document.querySelector('[data-wd-live-status]') || {}).textContent), null, {timeout: 60000});
    t.has(await words(t, '[data-wd-live-status]'), PC + ' did not answer in 30 seconds', 'the computer silent: the device gives up, and says who did not answer');
    await t.press('[data-wd-live-go="here"]');
    await seen(t, 'the device\'s own line', () => /on this device/.test((document.querySelector('[data-wd-live-by]') || {}).textContent));
    t.eq(await line.locator('bdi').textContent(), 'THE PAGE LINE OF THE MADE-UP TRANSLATOR', 'and reads the sentence itself');

    await t.open('/words/it-en/study');
    await seen(t, 'an exercise, the computer silent', () => !!(window.ParsehWords && ParsehWords.study && ParsehWords.study.current()));
    const all = await p.locator('#study-stage [data-wd-sentence] .wd-w').allTextContents(), w = ['il', 'Il', 'La', 'la', 'di', 'sul', 'dorme', 'rosso'].find(x => all.includes(x)) || all[0];
    await p.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: new RegExp('^' + w + '$')}).first().tap();
    await p.waitForSelector('[data-wd-cloud] [data-wd-entry]');
    t.has(await words(t, '[data-wd-cloud]'), 'on this device.', 'a word of a sentence opens its entry from what the device holds');
  } finally { dev.partnerBack(); }
});

journey('words: a pack taken from the paired computer, which is restarted at its work, then goes silent', {install: 'app', form: 'phone', device: async () => {
  const run = folder(), CTL = run + '/translator';
  await Deno.mkdir(CTL, {recursive: true});
  return {tree: 'empty', limits: true, partner: true, run, partnerEnv: {PARSEH_TRANSLATORS: FIX + '/fixedline.py', PARSEH_FIXEDLINE_CONTROL: CTL, PARSEH_WORDMACHINE_BATCH: '1'}};
}}, async t => {
  const {dev} = t, p = t.page, CTL = dev.run + '/translator', PT = dev.run + '/partner/corpus/it-en.words.db';
  await py('tests/app_device.py', 'words-pack', PT, '0', 'solo');
  const PC = await paired(t);
  await synced(device(t), t);
  const card = async page => { const c = page.locator('[data-wd-machine-card]'); await c.waitFor(); if (!(await c.evaluate(e => e.open))) await c.locator('summary').click(); return (await page.locator('[data-wd-pack-machine]').innerText()).replace(/\s+/g, ' '); };
  await t.open('/words/it-en/');
  await t.press('[data-wd-get]');
  await p.waitForSelector('[data-pack-state="current"]');
  await t.open('/words/it-en/');
  t.has(await card(p), 'no machine', 'the pack is taken, and carries no machine\'s reading yet');

  const desk = await (await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 860}})).newPage();
  try {
    const open = async () => { await desk.goto('https://127.0.0.1:' + dev.partnerPort + '/words/it-en/'); return card(desk); };
    await open();
    const piece = desk.locator('[data-wd-machine-tasks] .ptask'), button = n => piece.locator('button', {hasText: n}), says = async () => (await piece.innerText()).replace(/\s+/g, ' '), stands = (what, st) => t.until(what, async () => await piece.getAttribute('data-task-state') === st);
    await Deno.writeTextFile(CTL + '/short', '1');
    await desk.locator('[data-wd-machine-make]').click();
    await stands('the refusal', 'stopped');
    t.has(await says(), /needs about 3\.0 GB of memory.*Start again goes on from there/, 'too little memory on the computer: refused, in words');
    await Deno.remove(CTL + '/short');
    await Deno.writeTextFile(CTL + '/delay', '2');
    await button('Start again').click();
    await t.until('one sentence of three read', async () => /1 of 3/.test(await says()));
    await button('Stop').click();
    await stands('stopped by the person', 'stopped');
    t.has(await says(), /Stopped: [12] of 3 are here and are kept/, 'Stop keeps what was read, and says so');
    await Deno.writeTextFile(CTL + '/delay', '4');
    await button('Start again').click();
    await stands('at it again', 'running');
    await dev.partner.stop();
    t.ok(await there(PT + '.machine.part'), 'the computer ended at its work: what was read is kept');
    await Deno.writeTextFile(CTL + '/delay', '0');
    await dev.partner.start();
    let got = '';
    await t.until('the readings made', async () => /carries a machine/.test(got = await open()));
    t.has(got, 'of its 3 sentences', 'started again, it goes on by itself to the end');
    t.has(got, PC, 'and says on which computer they were made');
  } finally { await desk.context().close(); }

  await synced(device(t), t);
  await t.open('/words/it-en/');
  t.has(await card(p), 'no translator needed on this device', 'the next sync brings the pack with its readings');

  const set = (await t.post('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Kitchen'})).id;
  for (const word of ['cane', 'gatto', 'forno']) await t.post('/words/api/set-put', {code: 'it', gloss: 'en', id: set, word});
  await Deno.mkdir(dev.tree + '/words/it-en/schedule', {recursive: true});           // gatto was learnt a while ago, and is not due for years
  await Deno.writeTextFile(dev.tree + '/words/it-en/schedule/gatto.json', JSON.stringify({head: 'gatto', trans: '', level: 1, rank: 40, introduced: '2026-01-01T09:00:00+00:00',
    state: {state: 'review', due: '2036-01-01T09:00:00+00:00', step: 0, interval: 3650, ease: 2.5, reps: 1, lapses: 0, last_review: '2026-01-01T09:00:00+00:00'},
    history: [{at: '2026-01-01T09:00:00+00:00', rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}]}));
  dev.partnerAway();
  try {
    await t.open('/words/it-en/');
    await t.press(`[data-wl-set="${set}"] [data-wl-set-cram]`);
    await p.waitForSelector('[data-wd-cram-sheet] [data-wd-cram]');
    const before = await files(dev.tree + '/words/it-en');
    await t.press('[data-wd-cram-sheet] [data-wd-cram="all"]');
    await seen(t, 'a cram exercise, the computer silent', () => /cram=/.test(location.search) && !!(window.ParsehWords && ParsehWords.study && ParsehWords.study.current()));
    t.has(await words(t, '#study-counts'), /^Cram · Kitchen · 1 of 3$/, 'a set is crammed from the device alone');
    const h = hand(t), asked = [];
    for (let i = 0; i < 20 && !await h.shown('#study-cram-done'); i++) asked.push(await answer(h, asked.includes((await h.see(() => ParsehWords.study.current())).unit)));
    t.eq([new Set(asked).size, asked.length > 3], [3, true], 'every word of it is asked, a wrong one again before the end');
    t.has(await words(t, '[data-wd-cram-said]'), /^3 words · \d right at the first try/, 'and the end counts them');
    const now = await files(dev.tree + '/words/it-en');
    delete now['/pair.json']; delete before['/pair.json'];          // which of the two ways to cram was pressed last: the pair's, no word's
    t.eq(now, before, 'and nothing the device keeps of its words is touched');

    const W = (await t.get('/words/api/list?code=it&gloss=en&order=alpha&limit=100')).rows.find(x => x.key === 'gatto'), SAID = '[data-wd-again-said]';
    await t.open('/words/it-en/word/' + W.file);
    const kept = await files(dev.tree + '/words/it-en/schedule'), was = await words(t, SAID);
    await t.press('[data-wd-again]');
    await t.until('said', async () => await words(t, SAID) !== was);
    t.eq([await words(t, SAID), await h.shown('[data-wd-again]')], ['learning · comes back: now · first in your next session', false], 'Study again, the computer silent: said at once, and the button goes');
    await t.press('[data-wl-again-undo]');
    await t.until('undone', async () => await words(t, SAID) === was);
    t.eq([await files(dev.tree + '/words/it-en/schedule'), await h.shown('[data-wd-again]')], [kept, true], 'Undo puts its file back as it was, and the button');
  } finally { dev.partnerBack(); }
});

let MADE;
/* BY HAND, with a download (about 400 MB, and a disposable folder for the program: PARSEH_TEST_STT_DIR): no made-up
   translator, the computer gets quickmt through its own Reading help page.  Never in a check: tests/notrun.json. */
if (Deno.env.get('WAFTER_REAL')) journey('words: a sentence read by the paired computer with quickmt, got through its Reading help', {install: 'app', form: 'phone', device: async () => {
  const run = folder();
  await py('tests/words_after_harness.py', 'device', run + '/device');
  return {tree: 'empty', limits: true, partner: true, run};
}}, async t => {
  const {dev} = t, PC = await paired(t), pc = await (await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 900}})).newPage();
  await pc.goto('http://localhost:' + dev.partnerPort + '/settings/reading-help/');
  await pc.waitForSelector('#lang-it, [data-open="it"]');
  if (!await pc.locator('#lang-it').count()) await pc.locator('[data-open="it"]').click();
  await pc.locator('select[data-gloss="it"]').selectOption('en');
  const row = pc.locator('#lang-it [data-row="model:it-en~quickmt"]');
  await row.locator('[data-get]').click();
  if (await row.locator('[data-yes]').count()) await row.locator('[data-yes]').click();
  for (let i = 0; i < 1800; i++) {
    if (((await pc.evaluate(() => fetch('/mt/api/which?from=it&to=en').then(r => r.json()))).translator || {}).provider === 'quickmt') break;
    await new Promise(r => setTimeout(r, 1000));
  }
  await change(t, {direction: 'comprehension', types_off: ALONE});
  await answered(t);
  await t.press('[data-wd-live-go]:not([data-wd-live-go="here"])');
  const line = t.page.locator('[data-wd-live-line]');
  await line.waitFor();
  t.has(await line.locator('bdi').textContent(), /[a-z]/i, 'the line is quickmt\'s');
  t.eq(await line.locator('[data-wd-live-by]').textContent(), `Made by quickmt on ${PC}, when you asked.`, 'and says so');
});

journey('words: what a word means in its sentence, chosen by the paired computer', {install: 'app', form: 'phone', device: async () => {
  const run = folder(), src = run + '/src';
  MADE = JSON.parse((await py('tests/vocab_harness.py', 'build', src)).trim().split('\n').pop());
  return {tree: 'copy:' + src, limits: true, partner: true, run, partnerEnv: {SYNC_JOBS_FAKE: JSON.stringify({gloss: 0, caps_ttl: 1, timeout: 4})}};
}}, async t => {
  const {dev} = t, p = t.page, said = p.locator('.vocab-wrap').locator('.vr-pchoice .pch-eq, .vr-pchnone');
  await paired(t);
  await dev.partnerPost('/settings/api/devices/switches', {accept: true});
  const list = async () => {
    await t.open(MADE.multi_fa);
    await seen(t, 'the reader\'s list', () => !!(window.ParsehVocabReader && ParsehVocabReader.panel));
    await p.evaluate(() => ParsehVocabReader.panel.open());
    await p.waitForSelector('.vocab-wrap .vr-pch');
    await t.rest();
  };
  const ask = async () => {                  // the stand-in knows no forms: the rows are pressed in turn until one has something
    let s = '';
    for (let n = 0; n < 12 && await p.locator('.vocab-wrap .vr-pch').count(); n++) {
      const had = await said.count();
      await t.press('.vocab-wrap .vr-pch');
      await t.until('an answer', async () => await said.count() > had);
      s = await said.evaluateAll(a => (a.find(e => /^\[/.test(e.textContent)) || a[0]).textContent);
      if (!/nothing of its own/.test(s)) break;
    }
    return s;
  };
  await list();
  t.has(await ask(), /^\[.+\]/, 'the computer\'s choice is under its word');
  // one call and its answer (syncjobs.choose_now): no job is made of it, on the device or on the computer, so nothing of
  // it is ever in a record
  for (const [who, tree] of [['the device', dev.tree], ['the computer', dev.run + '/partner']]) {
    const kept = await Deno.readTextFile(tree + '/config/sync/jobs.json').catch(e => { if (e instanceof Deno.errors.NotFound) return '{}'; throw e; });
    const doc = JSON.parse(kept);
    t.eq([...Object.values(doc.asked || {}), ...Object.values(doc.doing || {})].filter(r => r.kind === 'choose').length, 0, who + ' keeps no record of the question');
  }
  await list();
  await dev.partnerPost('/settings/api/devices/switches', {accept: false});
  t.has(await ask(), 'not accept jobs', 'jobs switched off on the computer: said in words');
});

journey('words: a computer takes a paired computer\'s pack, and keeps up with it', {install: {harness: 'tests/sync_harness.py', args: ['serve', '{tree}', '{port}'], env: {PARSEH_PARENT_PID: String(Deno.pid)}}}, async t => {
  const p = t.page, A = await startServer({harness: 'tests/sync_harness.py', args: ['serve', '{tree}', '{port}'], env: {PARSEH_PARENT_PID: String(Deno.pid)}, ms: 90000});
  try {
    for (const s of [A, t.srv]) if (!await there(s.tree + '/root/lib')) await Deno.symlink(ROOT + '/lib', s.tree + '/root/lib');
    const pack = n => py('tests/app_device.py', 'words-pack', A.tree + '/corpus/it-en.words.db', String(n)), here = t.srv.tree + '/corpus/it-en.words.db', post = (route, body = {}) => t.post(route, body);
    const offer = await (await fetch(A.base + '/settings/api/devices/pair-start', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})).json();
    await post('/settings/api/devices/pair-enter', {code: offer.said, address: '127.0.0.1:' + A.port, fingerprint: offer.fingerprint});
    await pack(0);
    await synced(post, t);
    t.eq([(await state(t)).offers.length, await there(here)], [1, false], 'the sync says the other has the pack, and does not take it by itself');
    await t.open('/words/it-en/');
    t.has(await words(t, '[data-wd-get]'), 'Get it from ', 'the page offers it');
    await t.press('[data-wd-get]');
    await p.waitForSelector('[data-pack-state="current"]');
    const n = (await state(t)).pack.words;
    await pack(2);
    await synced(post, t);
    t.eq((await state(t)).pack.words, n + 2, 'the other builds it again: the next sync brings it unasked');
    await t.open('/words/it-en/');
    await t.press('[data-wd-pack-delete]');
    await t.press('[data-wd-pack-delete-go]');
    await p.waitForSelector('[data-status] [data-wd-get]');
    await synced(post, t);
    t.ok(!await there(here), 'deleted here, it is not brought back by the sync');
  } finally { await A.stop(); }
});
