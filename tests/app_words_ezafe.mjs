// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PERSIAN EZAFE ON A DEVICE (a0.8.4, A: the written signs), DRIVEN in the app mode at a phone's width.

   A REAL install (tests/applaunch.mjs) in the app mode, with no analyzer, holding a copy of a real Persian-English
   pack and the real Persian dictionary (tests/words_ezafe_device.py; PARSEH_EZAFE_FROM names the install they are
   copied from).  On its study page:

     - the cloze of حرف in «این کلمه با حرفِ بزرگ شروع می‌کند.»: the line says the answer's gap with no ezafe on it;
     - once answered (its word tapped on the bank, Check), the line whole says harf-e bozorg, the ezafe the sentence writes with a kasra.

     PARSEH_EZAFE_FROM=<a Parseh tree> deno run --allow-all tests/app_words_ezafe.mjs
     WORDS_SHOTS=<dir> saves the screenshots */
import { startDevice } from './applaunch.mjs';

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
}

const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wezafe-${crypto.randomUUID().slice(0, 8)}`;
const SHOTS = Deno.env.get('WORDS_SHOTS') || RUN;
// B (a pack assembled with the analyzer): another word and sentence, and the two lines wanted, by the environment
const E = k => Deno.env.get('PARSEH_EZAFE_' + k);
const WORD = E('WORD') || 'حرف', SENT = E('SENT') || 'این کلمه با حرفِ بزرگ شروع می‌کند.';
const BEFORE = E('BEFORE') || 'in kaleme bā ___ bozorg šoru\' mi-konad.';
const AFTER = E('AFTER') || 'in kaleme bā harf-e bozorg šoru\' mi-konad.';
const TAG = E('TAG') || 'app-ezafe';
await py(['tests/words_ezafe_device.py', 'device', RUN + '/device']);
const dev = await startDevice({tree: 'empty', partner: false, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN')});
try {
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  await dev.open('/words/fa-en/');
  const set = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'fa', gloss: 'en', changes: {direction: 'production'}})}).then(r => r.status));
  check(set === 200, 'the pair studies from the meaning to the word');
  await dev.open('/words/fa-en/study');
  const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 20000, 'an exercise');
  console.log('the exercise: form ' + r.form + ', word ' + JSON.stringify(r.word || r.key || '') + ', sentence ' + JSON.stringify(r.sentence_view && r.sentence_view.text));
  check(r.form === 1 && r.sentence_view, 'a cloze with its sentence: ' + (r.sentence_view && r.sentence_view.text));
  check(r.sentence_view.text === SENT, 'the sentence wanted');
  const tl = page.locator('#study-stage .ex-said.ex-card-transliteration');
  const before = (await tl.textContent()).trim();
  console.log('RAW line before the answer: ' + JSON.stringify(before));
  check(before === BEFORE, 'the answer\'s gap carries no ezafe: ' + BEFORE);
  await page.screenshot({path: SHOTS + '/' + TAG + '-before.png', fullPage: true});
  // answered on the bank, as a person taps it: its word, then Check
  const bank = page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button');
  const right = bank.filter({hasText: WORD});
  await ((await right.count()) ? right.first() : bank.first()).tap();
  await page.locator('#btn-check').tap();
  await until(() => tl.getAttribute('data-wd-translit-after').then(v => v !== null), 10000, 'the line whole');
  const after = (await tl.textContent()).trim();
  console.log('RAW line after the answer: ' + JSON.stringify(after));
  check(after === AFTER, 'once answered, the line whole: ' + AFTER);
  await page.screenshot({path: SHOTS + '/' + TAG + '-after.png', fullPage: true});
  console.log(`# ${n} passed`);
} finally {
  await dev.close();
}
