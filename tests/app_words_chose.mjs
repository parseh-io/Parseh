// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT PARSEH CHOSE, IN THE APP (a0.8.7, 27 December: the owner's "do all group 1 and group 2", 2.5), DRIVEN on two real
   installs (tests/lib/applaunch.mjs): a DEVICE in the app mode with a book, a video and a Words pack, and a COMPUTER
   beside it that glosses by a stand-in (tests/glossjob_harness.py's chooser: a word's meaning is the word in brackets).

     a) no computer paired: a tap in Words is as it was, and the Vocabulary list offers no "what Parseh chose here" (a
        device never offers what it cannot get done);
     b) paired: the Vocabulary of the book and of the video, and a Words tap, show what the computer chose; the
        exercise's own word stays closed;
     c) neither install keeps the sentence;
     e) the wait (a sentence not read yet takes the computer some seconds): the sheet of the book and of the video and
        the cloud of Words say at once that the computer is asked, and what stands under does not move when it answers;
        the list's button is a finger's size; the vocabulary line puts its word first, whatever its letters;
     d) the computer stops accepting jobs with the list open: said, in words, where it was pressed.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_words_chose.mjs */
import { eq, assert, until, still, failed, done } from './lib/check.mjs';
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { small } from './lib/targets.mjs';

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
await Deno.mkdir(TMP + '/dict', {recursive: true});
await py(['-c', `
import sys
sys.path.insert(0, 'tests')
import paths; paths.put()
from test_wordpack import make_dict
make_dict(sys.argv[1], [(i, w, 'noun', s, f) for i, (w, s, f) in enumerate([
    ('جا', 'place', ['جای']), ('دنیا', 'world', []), ('هیچ', 'nothing', []), ('خشک', 'dry', []), ('تر', 'wet', []),
    ('ایران', 'Iran', []), ('مثل', 'like', []), ('سال', 'year', []), ('پنج', 'five', []), ('پس', 'then', []),
    ('بودن', 'to be', ['است'])], 1)])`, TMP + '/dict/fa.db']);
let dev = null;
try {
  dev = await startDevice({tree: 'copy:' + TMP, partner: true, form: 'phone',
                           partnerEnv: {SYNC_JOBS_FAKE: JSON.stringify({gloss: 0, caps_ttl: 1, timeout: 4}), PARSEH_FAKE_CHOOSE_S: '1.5'}});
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
    else {
      eq(await small(p, '.vocab-wrap'), [], `${what}, Vocabulary: every control of the list is a finger's size, 48 px`);
      await p.locator('.vocab-wrap .vocab-test').tap();
      eq(await small(p, '.vocab-wrap'), [], `${what}, Vocabulary, Test myself: every control 48 px`);
      await p.locator('.vocab-wrap .vocab-test').tap();
    }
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
    eq(await small(p, '.vocab-wrap'), [], `${what}, Vocabulary, answered: every control 48 px`);
    return t;
  };
  // a tap on a word of a Words exercise the exercise does not ask -> the cloud
  const wordsTap = async (before = async () => {}) => {
    await dev.open('/words/fa-en/study');
    for (let n = 0; n < 8; n++) {
      await p.goto(new URL('/words/fa-en/study', p.url()).href);
      await until(() => p.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 'an exercise', {ms: 15000});
      const w = p.locator('#study-stage [data-wd-sentence] .wd-w:not([data-wd-asked])');
      if (!await w.count()) continue;
      const said = (await w.last().textContent()).trim();
      await new Promise(r => setTimeout(r, 1000));
      await before();
      await w.last().tap();
      await until(async () => !/Looking it up/.test(await p.locator('[data-wd-cloud]').textContent()), 'the cloud', {ms: 8000});
      return said;
    }
    throw Error('no exercise with a sentence to tap');
  };

  // every frame while the answer comes: is the computer said to be asked, is its answer there, where do the entries stand
  const watch = (root, entry) => p.evaluate(([root, entry]) => {
    const S = window.__seen = [];
    (function f() {
      if (window.__seen !== S) return;
      const c = document.querySelector(root), e = c && c.querySelector(entry);
      if (e) S.push({asking: /Asking your computer/.test(c.textContent), chosen: !!c.querySelector('.pch'), y: Math.round(e.getBoundingClientRect().top)});
      requestAnimationFrame(f);
    })();
  }, [root, entry]);
  const waited = async what => {
    await until(() => p.evaluate(() => __seen.some(x => x.chosen)), what + ': the answer', {ms: 40000});
    await new Promise(r => setTimeout(r, 400));
    const s = await p.evaluate(() => { const S = __seen; window.__seen = null; return S; });
    const before = s.filter(x => !x.chosen).pop(), after = s.filter(x => x.chosen);
    assert(before && before.asking, what + ': while it waits it says that the computer is asked');
    const how = await p.evaluate(() => (document.querySelector('.pch-how') || {}).textContent || '');
    assert(/, on \S/.test(how) || /^read, on /.test(how), what + ': which computer answered is said (a0.8.8): ' + how);
    const moved = Math.max(...after.map(x => Math.abs(x.y - (before ? before.y : 1e6))));
    assert(moved <= 1, `${what}: nothing under it moves when the answer lands (${moved}px)`);
  };
  // the dictionary's sheet of a phrase with no vocabulary line
  const sheet = async (path, what, chunk) => {
    await dev.open(path);
    await until(() => p.evaluate(() => typeof DICT === 'undefined' || !!DICT.words), what + ': the dictionary', {ms: 15000});
    await new Promise(r => setTimeout(r, 1500));
    await p.evaluate(() => { if (typeof setHover === 'function') setHover(true); });      // a tap opens the book's cloud
    const c = await chunk();
    await c.evaluate(e => e.scrollIntoView({block: 'center'}));
    await new Promise(r => setTimeout(r, 300));
    await watch('.m-dsheet', '.ddict');
    await c.tap();
    const b = p.locator('#cloud .mkdict');
    await until(async () => await b.isVisible() || await p.locator('.m-dsheet').count(), what + ': the cloud', {ms: 8000});
    if (await b.isVisible()) await b.tap();
    await waited(what);
    eq(await small(p, '.m-dsheet, #cloud'), [], what + ': every control of the sheet 48 px');
    await p.evaluate(() => { document.querySelector('.m-dsbody').scrollTop = 0; });
    eq(await p.evaluate(() => document.querySelector('.m-dsbody').scrollTop), 0, what + ': the phrase\'s own gloss, over the answer, is still in view');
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
  // e) the wait
  await sheet(MADE.multi_fa, 'book, the sheet', async () => {
    const n = await p.evaluate(() => [...document.querySelectorAll('.p1 [data-c]')].map(e => +e.dataset.c).find(n => SRC[n] && SRC[n][1] && !SRC[n][4]));
    return p.locator(`.p1 [data-c="${n}"]`).first();
  });
  await sheet(`/youtube/v/${MADE.fa_macro}/`, 'video, the sheet', async () => p.locator('.seg .fa .w').filter({hasText: 'است'}).first());
  for (const [voc, first, last, dir] of [['تماس گرفتن tamās gereftan to call', 'تماس', 'call', 'rtl'], ['casa kaza house', 'casa', 'house', 'ltr']]) {
    const x = await p.evaluate(([voc, first, last, dir]) => {
      const b = ParsehChoice.block([{word: first, lemma: first, equivalent: last, voc, voc_shown: voc, alts: []}], {lang: 'fa', dir, copy: true, kind: 'video'});
      document.body.appendChild(b);
      const t = b.querySelector('.pch-voc code').firstChild, at = w => {
        const r = document.createRange(); r.setStart(t, t.data.indexOf(w)); r.setEnd(t, t.data.indexOf(w) + w.length);
        return r.getBoundingClientRect().left;
      };
      const out = [at(first), at(last)];
      b.remove();
      return out;
    }, [voc, first, last, dir]);
    assert(x[0] < x[1], `the vocabulary line of a ${dir} word: the word first (${x.map(Math.round)})`);
  }
  const word = await wordsTap(() => watch('[data-wd-cloud]', ':scope > :not(.pchoice)'));
  await waited('Words, the cloud');
  const eqv = p.locator('[data-wd-cloud] [data-wd-chose] .pch-eq');
  await until(() => eqv.count(), 'Words: the computer\'s choice', {ms: 40000});
  assert((await eqv.textContent()).startsWith('[' + word), `Words: what the computer chose for ${word}`);
  eq(await small(p, '[data-wd-cloud]'), [], 'Words, the cloud: every control 48 px');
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
