// SPDX-License-Identifier: GPL-3.0-or-later
/* AFTER THE ANSWER, ON A DEVICE: ITS OWN TRANSLATOR, OR A LINKED COMPUTER'S THROUGH A JOB (a0.8.3; docs/words.md
   "After the answer", docs/sync.md "A sentence read by a linked computer").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode at a phone's width, holding the Italian-English
   pack, the Italian dictionary and a corpus (tests/words_after_harness.py), and a COMPUTER beside it over TLS,
   paired through the real pairing, its "accept jobs" on.  The device's own translator is the tests' made-up one that
   runs in the page (pageline); the computer's runs on it (fixedline) -- or, with WAFTER_REAL=1, NO made-up
   translator anywhere and the computer gets quickmt's Italian -> English through its own Settings -> Reading help
   page, from Hugging Face (about 400 MB with the CTranslate2 program; PARSEH_TEST_STT_DIR names the disposable folder
   the program goes to).

     - before the answer: no live reading's button, nothing asked of a job or a translator;
     - after it: "Translate it on this device" and "Translate it on <computer>", each saying where; the computer's
       line comes back through the job -- tagged, credited "on <computer>", with its translator's caution -- and the
       round trip is timed (WAFTER_TIMES=<file> writes the times); the device's own line says "on this device";
     - the job's record on the device keeps neither the sentence nor its reading once read;
     - the computer's "accept jobs" off: said in words at once;
     - the computer stopped (SIGSTOP: silence, not refusal): the page gives up in words within its deadline, saying
       how long it waited and offering the device's own translator.

     deno run --allow-all tests/app_words_after.mjs */
import { startDevice } from './lib/applaunch.mjs';
import { assert, until, sleep, done } from './lib/check.mjs';

async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}
const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const FIX = ROOT + '/tests/fixtures/translators';
const REAL = !!Deno.env.get('WAFTER_REAL');
const FIXED = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR', PAGE_LINE = 'THE PAGE LINE OF THE MADE-UP TRANSLATOR';

// the computer's translator: the partner takes this process's environment (applaunch.mjs), the device its own
if (REAL) Deno.env.delete('PARSEH_TRANSLATORS');
else Deno.env.set('PARSEH_TRANSLATORS', FIX + '/fixedline.py');
const RUN = Deno.env.get('WAFTER_RUN') || `${Deno.env.get('TMPDIR') || Deno.env.get('HOME') + '/.cache/parseh-tests-tmp'}/run-wafter-${crypto.randomUUID().slice(0, 8)}`;
await py(['tests/words_after_harness.py', 'device', RUN + '/device']);
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN'),
  env: {PARSEH_TRANSLATORS: FIX + '/pageline.py'}});
const times = [];
try {
  // the device's own translator, installed as its Reading help would (pageline: a file of its own)
  await Deno.mkdir(dev.tree + '/root/mt/pageline', {recursive: true});
  await Deno.writeTextFile(dev.tree + '/root/mt/pageline/it-en', 'made up\n');
  assert((await dev.pair()).body.ok, 'the device is paired with the computer, through the real pairing');
  const me = (await dev.partnerPost('/settings/api/devices/state')).body.this;
  const PC = me.name;
  const PB = 'https://127.0.0.1:' + dev.partnerPort;

  if (REAL) {
    console.log('the computer gets quickmt (Italian -> English) through its own Settings -> Reading help');
    const pc = await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 900}});
    const rh = await pc.newPage();
    await rh.goto('http://localhost:' + dev.partnerPort + '/settings/reading-help/');   // this computer's own address
    await rh.waitForSelector('#lang-it, [data-open="it"]', {timeout: 30000});
    // a language not on the shelf is one line until opened; then glossed in English
    if (!(await rh.locator('#lang-it').count())) {
      await rh.locator('[data-open="it"]').click();
      await rh.locator('#lang-it').waitFor();
    }
    await rh.locator('select[data-gloss="it"]').selectOption('en');
    await sleep(300);
    const row = rh.locator('#lang-it [data-row="model:it-en~quickmt"]');
    await row.waitFor({timeout: 30000});
    const t0 = Date.now();
    await row.locator('[data-get]').click();
    const yes = row.locator('[data-yes]');
    if (await yes.count()) await yes.click();
    await until(async () => (await rh.evaluate(() => fetch('/mt/api/which?from=it&to=en').then(r => r.json()))).translator?.provider === 'quickmt', 'quickmt installed on the computer', {ms: 30 * 60000});
    assert(true, 'quickmt is the computer\'s translator for Italian -> English, got through its Reading help page');
    times.push({what: 'quickmt got through the Reading help', s: (Date.now() - t0) / 1000});
    await pc.close();
  }

  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  page.asked = [];
  page.on('request', r => { if (/\/words\/api\/(dict|live-)|\/mt\/api\/translate/.test(r.url())) page.asked.push(r.url()); });
  await dev.open('/words/it-en/');
  const set = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'it', gloss: 'en', changes: {direction: 'comprehension', types_off:
      // a word new to the learner may be asked alone on a card (a0.8.7's draw), which has no sentence to read: the
      // types with one, and which answered() below knows how to answer
      ['build', 'whole', 'word', 'word_meaning', 'picture_word', 'picture_choice', 'picture_name', 'match', 'match_pictures']}})}).then(r => r.status));
  assert(set === 200, 'the pair studies from the word to its meaning');

  async function answered() {
    page.asked = [];
    await dev.open('/words/it-en/study');
    const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 'an exercise', {ms: 15000});
    await sleep(500);   // a moment in which a stray live button or ask would show: none must, before the answer
    assert(await page.locator('[data-wd-live]').count() === 0, `before the answer (form ${r.form}): no live reading's button`);
    assert(page.asked.length === 0, 'and nothing asked of a job, a translator or the dictionary\'s door');
    if (r.form === 5) await page.locator('#study-stage .ex-option[data-correct="0"]').first().tap();
    else if (r.form === 2) await page.locator('#study-stage .ex-typed-input').fill('zzz');
    else if (r.form === 1) await page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button').first().tap();
    await page.locator('#btn-check').tap();
    await until(() => page.locator('[data-wd-live-go]').count().then(c => c >= 1), 'the live reading\'s buttons', {ms: 15000});
    return r;
  }
  const r = await answered();
  const here = page.locator('[data-wd-live-go="here"]'), there = page.locator('[data-wd-live-go]:not([data-wd-live-go="here"])');
  await until(() => there.count(), 'the computer\'s button', {ms: 10000});
  assert(await here.textContent() === 'Translate it on this device', 'after the answer: "Translate it on this device"');
  assert(await there.textContent() === 'Translate it on ' + PC, `and "Translate it on ${PC}"`);
  for (const b of [here, there]) {
    const h = await b.evaluate(x => x.getBoundingClientRect().height);
    assert(h >= 48, `each a finger's button (${h} px)`);
  }
  const line = page.locator('[data-wd-live-line]');
  // THE COMPUTER, THROUGH THE JOB, timed from the tap to the line
  for (let k = 0; k < 5; k++) {
    await page.evaluate(() => { const l = document.querySelector('[data-wd-live-line]'); if (l) l.remove(); });
    const t0 = Date.now();
    await there.tap();
    await until(() => line.count(), 'the computer\'s line', {ms: 60000});
    times.push({what: 'a job\'s round trip, tap to line', s: (Date.now() - t0) / 1000});
  }
  const got = await line.locator('bdi').textContent();
  if (REAL) assert(got && got !== FIXED && !/\(it gave nothing back\)/.test(got) && /[a-z]/i.test(got), 'the computer\'s line, made by quickmt: ' + got);
  else assert(got === FIXED, 'the computer\'s line came back through the job: ' + got);
  const by = await line.locator('[data-wd-live-by]').textContent();
  assert(by === `Made by ${REAL ? 'quickmt' : 'The made-up translator of the tests'} on ${PC}, when you asked.`, 'credited, and where: ' + by);
  const warn = await line.locator('[data-wd-live-warn]').textContent();
  assert(warn && warn.length > 10, 'with its translator\'s own caution sentence: ' + warn);
  assert(await line.locator('.wd-machine-tag').textContent() === 'A machine’s reading', 'tagged as a machine\'s reading');
  console.log('  times: ' + times.map(t => t.s.toFixed(2)).join(', ') + ' s');
  // THE RECORD KEEPS NOTHING OF IT
  let text = '', mine = [];
  await until(async () => {
    text = await Deno.readTextFile(dev.tree + '/config/sync/jobs.json');
    mine = [];
    (function walk(v) { if (v && typeof v === 'object') { if (v.kind === 'translate' && v.id) mine.push(v); else Object.values(v).forEach(walk); } })(JSON.parse(text));
    return mine.length >= 5;
  }, 'the device\'s job record holding the five translate jobs', {ms: 15000});
  assert(mine.length >= 5, `the device's job record holds the ${mine.length} translate jobs it asked`);
  assert(!text.includes(r.sentence_view.text) && !text.includes(got), 'and keeps neither the sentence nor its reading');
  // THE DEVICE'S OWN
  await here.tap();
  await until(() => line.locator('[data-wd-live-by]').textContent().then(t => /on this device/.test(t)), 'the device\'s line', {ms: 15000});
  assert(await line.locator('bdi').textContent() === PAGE_LINE, 'the device\'s own translator\'s line');
  assert(await line.locator('[data-wd-live-by]').textContent() === 'Made by The made-up translator that runs in the page on this device, when you asked.',
    'said to be made on this device');

  // "ACCEPT JOBS" OFF on the computer: said at once, in words
  await dev.partnerPost('/settings/api/devices/switches', {accept: false});
  await sleep(16000);                               // what the device last heard is used for FRESH (15 s)
  await answered();
  const st = page.locator('[data-wd-live-status]');
  const why = page.locator('[data-wd-live-why]');
  await until(() => why.count(), 'the computer\'s reason', {ms: 10000});
  assert(await there.count() === 0, 'a computer that accepts no jobs is not offered a button');
  assert(await why.textContent() === `${PC} does not accept jobs: turn on “Accept jobs from paired devices” in its Settings → Devices, under Jobs.`,
    'it says why, in words: ' + await why.textContent());
  assert(await here.count() === 1, 'and the device\'s own button stays');
  await dev.partnerPost('/settings/api/devices/switches', {accept: true});
  await sleep(16000);                               // FRESH again (15 s): the device must hear the switch back on

  // THE COMPUTER SILENT (SIGSTOP): given up in words within the page's deadline
  await answered();
  await until(() => there.count(), 'the computer\'s button', {ms: 15000});
  assert(dev.partnerAway(), 'the computer is stopped: it answers nothing');
  const t2 = Date.now();
  await there.tap();
  await until(() => st.textContent().then(t => /did not answer/.test(t)), 'the give-up', {ms: 45000});
  const waited = (Date.now() - t2) / 1000;
  times.push({what: 'the give-up, a silent computer', s: waited});
  const said = await st.textContent();
  assert(waited <= 35, `given up within the deadline (${waited.toFixed(1)} s)`);
  assert(new RegExp(PC + ' did not answer in 30 seconds: it may be off, asleep or out of reach of this device, so the job was taken back\\. ' +
    'Translate it on this device instead, if you like\\.').test(said), 'said in words, how long it waited, the device\'s own offered: ' + said);
  assert(await here.isEnabled(), 'and the device\'s own button is there to press');
  dev.partnerBack();
  const errs = (page.errors || []).filter(e => !/ResizeObserver/.test(e));
  assert(errs.length === 0, 'no page error: ' + errs.join(' | '));
} finally {
  const out = Deno.env.get('WAFTER_TIMES');
  if (out) await Deno.writeTextFile(out, JSON.stringify(times, null, 1));
  await dev.close();
}
done();
