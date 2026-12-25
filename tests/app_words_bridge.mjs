// SPDX-License-Identifier: GPL-3.0-or-later
/* A COMPOUND IN A SENTENCE, AND A PAIR WITHOUT ENGLISH, IN THE APP (a0.8.4, the Words alignment brief's D4-D5, A7
   and F2; the pages' side).  A REAL install in app mode at a phone's width (tests/lib/applaunch.mjs), holding what its
   computer's sync brings (tests/words_bridge_harness.py device):

     - on دیروز's card «من دیروز آن را برای او سفارش دادم.»: both pieces of سفارش دادن marked, one line for them;
       after the answer a tap on either piece opens the compound's entry, its pieces marked;
     - Persian-Italian's card: a device builds nothing, so it says nothing of English's material and offers no
       build; the pack's check says its numbers alone (no "Build it again" on a device).

     deno run --allow-all tests/app_words_bridge.mjs */
import { startDevice } from './lib/applaunch.mjs';
import { SCHED, fileOf } from './lib/words_f_common.mjs';

let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(200);
  }
}
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout);
}
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/app-${name}.png`, fullPage: true});
}

const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wbridge-${crypto.randomUUID().slice(0, 8)}`;
await py(['tests/words_bridge_harness.py', 'device', RUN + '/device']);
const dev = await startDevice({tree: 'empty', form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN')});
let failed = null;
try {
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  const api = (path, body) => page.evaluate(([p, b]) => fetch(p, {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(b)}).then(r => r.json()), [path, body]);
  await dev.open('/words/fa-it/');
  await until(() => page.locator('[data-wd-check]').count(), 15000, 'the Persian-Italian card');
  check(await page.locator('[data-wd-build-bridge], [data-wd-build], [data-wd-build-stop]').count() === 0,
        'Persian-Italian on a device: no English material to get, no build');
  const ck = (await page.locator('[data-wd-check]').textContent()).trim();
  check(ck === '509 of 875 meanings are words like "non" or "il".', 'the pack\'s check, its numbers alone: ' + ck);
  await shot(page, 'bridge-fa-it-card');

  // دیروز's card on its sentence with the compound: every other sentence of it blocked, the schedule written until
  // the meaning choice comes
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
  const TARGET = 'من دیروز آن را برای او سفارش دادم.';
  const sents = JSON.parse(await py(['-c', `import json, sqlite3; c = sqlite3.connect(${JSON.stringify(RUN + '/device/corpus/fa-en.words.db')}); ` +
    `print(json.dumps([{"ref": r[0], "src": r[1]} for r in c.execute("SELECT ref, src FROM sent WHERE key = ?", ("دیروز",))], ensure_ascii=False))`]));
  check(sents.some(s => s.src === TARGET), 'دیروز\'s card has the sentence');
  const words = `${RUN}/device/words/fa-en`;
  await Deno.mkdir(`${words}/schedule`, {recursive: true});
  const refs = {};
  for (const s of sents) if (s.src !== TARGET) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
  await Deno.writeTextFile(`${words}/blocked.json`, JSON.stringify({refs}));
  let r = null;
  for (let k = 0; k < 60 && !r; k++) {
    await Deno.writeTextFile(`${words}/schedule/${fileOf('دیروز')}`, JSON.stringify(SCHED.mature('دیروز', k)));
    const got = await api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}});
    if (got && got.unit === 'دیروز' && got.form === 5 && (got.help || []).length) r = got;
  }
  check(r, 'the meaning choice of دیروز on its sentence, with its help, is drawn on the device');
  await dev.open('/words/fa-en/study');
  await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'the exercise');
  const helps = page.locator('#study-stage .wd-help');
  const marked = await helps.allTextContents();
  check(JSON.stringify(marked) === JSON.stringify(['سفارش', 'دادم']), 'every piece of the compound is marked: ' + JSON.stringify(marked));
  await helps.nth(0).tap();
  await until(() => page.locator('.wd-help-says').first().isVisible(), 5000, 'the help\'s line');
  const said = (await page.locator('.wd-help-says').first().textContent()).trim();
  check(said === 'سفارش دادم — to order', 'one line for the compound: ' + said);
  await shot(page, 'bridge-help');
  await page.locator('#study-stage .ex-option[data-correct="1"]').tap();
  await page.locator('#btn-check').tap();
  await until(() => page.locator('#study-result').textContent().then(t => /^Right/.test(t)), 8000, 'the verdict');
  for (const k of [1, 0]) {
    await page.keyboard.press('Escape');
    await helps.nth(k).tap();
    const head = await until(() => page.locator('[data-wd-cloud] .wd-cloud-word').first().textContent(), 8000, 'the cloud');
    check(head === 'سفارش دادن', `after the answer a tap on ${marked[k]} opens the compound's entry (${head})`);
    const open = await helps.evaluateAll(xs => xs.map(x => x.getAttribute('aria-expanded')));
    check(open.every(x => x === 'true'), 'its pieces marked');
  }
  await shot(page, 'bridge-tap-after');
  check(!(page.errors || []).length, 'no page error: ' + JSON.stringify(page.errors || []));
} catch (e) {
  failed = e;
} finally {
  await dev.close();
}
if (failed) { console.log(String(failed.stack || failed)); console.log(`app_words_bridge: ${n} passed, 1 failed`); Deno.exit(1); }
console.log(`app_words_bridge: ${n} passed, 0 failed`);
