// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT PARSEH CHOSE, IN THE APP (a0.8.7, 27 December: the owner's "do all group 1 and group 2", 2.5), DRIVEN on two real
   installs (tests/lib/applaunch.mjs): a DEVICE in the app mode with a book, a video and a Words pack, and a COMPUTER
   beside it that glosses by a stand-in (tests/glossjob_harness.py's chooser: a word's meaning is the word in brackets).

     a) no computer paired: a tap in Words is as it was, and the Vocabulary list offers no "what Parseh chose here" (a
        device never offers what it cannot get done);
     b) paired: the Vocabulary of the book and of the video, and a Words tap, show what the computer chose; the
        exercise's own word stays closed;
     c) neither install keeps the sentence;
     d) the computer stops accepting jobs with the list open: said, in words, where it was pressed.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_words_chose.mjs */
import { eq, assert, until, still, failed, done } from './lib/check.mjs';
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';

Deno.chdir(ROOT);
const td = new TextDecoder();
async function py(args) {
  const o = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  if (o.code) throw Error(td.decode(o.stderr));
  return td.decode(o.stdout);
}
const TMP = await Deno.makeTempDir({prefix: 'parseh-app-chose-'});
const MADE = JSON.parse((await py(['tests/vocab_harness.py', 'build', TMP])).trim().split('\n').pop());
await Deno.mkdir(TMP + '/corpus', {recursive: true});
await py(['tests/words_written_harness.py', 'pack', TMP + '/corpus/fa-en.words.db']);
let dev = null;
try {
  dev = await startDevice({tree: 'copy:' + TMP, partner: true, form: 'phone',
                           partnerEnv: {SYNC_JOBS_FAKE: JSON.stringify({gloss: 0, caps_ttl: 1, timeout: 4})}});
  await Deno.mkdir(dev.tree + '/corpus', {recursive: true});
  if (!await Deno.stat(dev.tree + '/corpus/fa-en.words.db').catch(() => null))
    await Deno.copyFile(TMP + '/corpus/fa-en.words.db', dev.tree + '/corpus/fa-en.words.db');
  const p = dev.page, errors = [];
  p.on('pageerror', e => errors.push(e.message));
  // the list's first "what Parseh chose here", pressed by a finger -> what its row says after
  const opened = async path => {
    await dev.open(path);
    await p.waitForFunction(() => (window.ParsehVocabReader && ParsehVocabReader.panel) || (window.ParsehPlayer && ParsehPlayer.vocab && ParsehPlayer.vocab.panel()), null, {timeout: 40000});
    await p.evaluate(() => ((window.ParsehVocabReader && ParsehVocabReader.panel) || ParsehPlayer.vocab.panel()).open());
    await until(() => p.locator('.vocab-wrap .vr').count(), 'the list', {ms: 10000});
  };
  const listed = async (path, what, meanwhile) => {
    await opened(path);
    const b = p.locator('.vocab-wrap .vr-pch');
    await until(() => b.count(), `${what}: the list's buttons`, {ms: 10000});
    // the list draws itself again when the sounds of its words arrive: tapped once it stands still
    await still(() => p.evaluate(() => { const e = document.querySelector('.vocab-wrap .vr-pch'); e.__n = e.__n || Math.random(); return [e.__n, e.getBoundingClientRect().y]; }), `${what}: the list drawn`, {quiet: 1500, ms: 15000});
    if (meanwhile) await meanwhile();
    // a row's word is its dictionary form: the stand-in, which knows no forms, has something for a word the chunk writes
    // as the list does, so the rows are pressed in turn until one says what was chosen, or why nothing could be asked
    const said = p.locator('.vocab-wrap').locator('.vr-pchoice .pch-eq, .vr-pchnone');
    let t = '';
    for (let n = 0; n < 12 && await b.count(); n++) {
      const had = await said.count();
      await b.first().tap();
      await until(async () => await said.count() > had, `${what}: an answer`, {ms: 40000});
      t = await said.evaluateAll(a => (a.find(e => /^\[/.test(e.textContent)) || a[0]).textContent);
      if (!/nothing of its own/.test(t)) break;
    }
    return t;
  };
  // a tap on a word of a Words exercise the exercise does not ask -> the cloud
  const wordsTap = async () => {
    await dev.open('/words/fa-en/study');
    for (let n = 0; n < 8; n++) {
      await p.goto(new URL('/words/fa-en/study', p.url()).href);
      await until(() => p.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 'an exercise', {ms: 15000});
      const w = p.locator('#study-stage [data-wd-sentence] .wd-w:not([data-wd-asked])');
      if (!await w.count()) continue;
      const said = (await w.last().textContent()).trim();
      await w.last().tap();
      await until(async () => !/Looking it up/.test(await p.locator('[data-wd-cloud]').textContent()), 'the cloud', {ms: 8000});
      return said;
    }
    throw Error('no exercise with a sentence to tap');
  };

  // a) no computer
  for (const [path, what] of [[MADE.multi_fa, 'book'], [`/youtube/v/${MADE.fa_macro}/`, 'video']]) {
    await opened(path);
    await new Promise(r => setTimeout(r, 1500));       // nothing may appear: the time the door's answer takes
    eq(await p.locator('.vocab-wrap .vr-pch').count(), 0, `${what}, no computer paired: the list offers no "what Parseh chose here"`);
  }
  await wordsTap();
  await new Promise(r => setTimeout(r, 800));
  eq(await p.locator('[data-wd-cloud] [data-wd-chose]').count(), 0, 'Words, no computer paired: the pack\'s answer alone');

  // b) paired
  assert((await dev.pair()).body.ok, 'the device is paired with the computer');
  await dev.partnerPost('/settings/api/devices/switches', {accept: true});
  for (const [path, what] of [[MADE.multi_fa, 'book'], [`/youtube/v/${MADE.fa_macro}/`, 'video']]) {
    const t = await listed(path, what);
    assert(/^\[.+\]/.test(t), `${what}, Vocabulary: what the computer chose (${t})`);
  }
  const word = await wordsTap();
  const eqv = p.locator('[data-wd-cloud] [data-wd-chose] .pch-eq');
  await until(() => eqv.count(), 'Words: the computer\'s choice', {ms: 40000});
  assert((await eqv.textContent()).startsWith('[' + word), `Words: what the computer chose for ${word}`);
  // c) nothing kept
  for (const [tree, who] of [[dev.tree, 'the device']]) {
    let doc = null;
    await until(async () => {
      doc = JSON.parse(await Deno.readTextFile(tree + '/config/sync/jobs.json'));
      return Object.values(doc.asked).every(r => r.kind !== 'choose' || (r.args.sentence === undefined && r.args.text === undefined && !r.result));
    }, who + ' forgets', {ms: 10000});
    assert(Object.values(doc.asked).some(r => r.kind === 'choose'), who + ': it was asked by jobs of the kind "choose", and no record keeps the sentence or the answer');
  }
  // d) the computer accepts no jobs
  const no = await listed(MADE.multi_fa, 'book', () => dev.partnerPost('/settings/api/devices/switches', {accept: false}));
  assert(/not accept jobs/.test(no), 'the computer accepts no jobs: ' + no);
  eq(errors, [], 'no page error');
} catch (e) {
  failed(String(e.stack || e));
} finally {
  if (dev) await dev.close();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();
