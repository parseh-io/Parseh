// SPDX-License-Identifier: GPL-3.0-or-later
/* A WORD OF THE SENTENCE, TAPPED ON A DEVICE WHOSE COMPUTER IS AWAY (a0.8.1, lane D, workstream 5).

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode at a phone's width, holding the Italian-English
   practice pack its computer's sync brings and the Italian dictionary of the reading help, and a COMPUTER beside it,
   paired.  The computer is then STOPPED (SIGSTOP: silence, as an unreachable computer is, not a refused
   connection), and on the device's study page:

     - a tap on a word of the sentence opens its cloud, from the device's own dictionary (sul: su, "on"), at once;
     - "Copy the sentence" puts the sentence with its gap on the clipboard, read back from it;
     - the answer is checked and the translation appears in its block, all with the computer silent;
     - (workstream 7) recall chosen on the computer for Italian-English reaches the device with the sync, Persian-
       English keeps the door's way, and the device asks Italian-English from the translation, the computer silent.

     deno run --allow-all tests/app_words_sentence.mjs */
import { startDevice } from './lib/applaunch.mjs';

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

// the device's pack and dictionary are in its tree before it starts (its server points the reading help at the
// tree's dict/ when there is one: tests/cardkit_harness.py)
const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wsent-${crypto.randomUUID().slice(0, 8)}`;
await py(['tests/words_sentence_harness.py', 'device', RUN + '/device']);
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN')});
try {
  check((await dev.pair()).body.ok, 'the device is paired with the computer');
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: dev.base});
  // a word kept on the bank: the cloze, whichever word comes first
  await dev.open('/words/it-en/');
  const set = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'it', gloss: 'en', changes: {direction: 'production'}})}).then(r => r.status));
  check(set === 200, 'the pair studies from the meaning to the word');

  console.log('the computer away (SIGSTOP)');
  check(dev.partnerAway(), 'the computer is stopped: it answers nothing');
  // THE NEW WORD IS DRAWN (a0.8.5: seeded by the day and the pair's answers), and a word of the fixture may have no
  // sentence: another word, written as a review due far ahead with k answers behind it, moves the pair's seed until the
  // device's own `next` brings a cloze on its sentence (as tests/words_sentence.mjs and tests/app_words_bridge.mjs)
  const old = '2026-01-10T09:00:00+00:00';
  const later = k => ({head: 'mela', trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
  const wdir = `${RUN}/device/words/it-en`;
  await Deno.mkdir(`${wdir}/schedule`, {recursive: true});
  let cloze = false;
  for (let k = 0; k < 60 && !cloze; k++) {
    await Deno.writeTextFile(`${wdir}/schedule/mela.json`, JSON.stringify(later(k)));
    const got = await page.evaluate(() => fetch('/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code: 'it', gloss: 'en', filter: {}})}).then(r => r.json()));
    const ex = got && (got.sentence_view ? got : got.exercise);         // the door's answer is the exercise, flattened
    cloze = !!(ex && ex.form === 1 && ex.sentence_view);
  }
  check(cloze, 'the device draws a cloze on its sentence');
  const t0 = Date.now();
  await dev.open('/words/it-en/study');
  const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'an exercise');
  check(r.form === 1 && r.sentence_view, 'the study page draws a cloze with its sentence: ' + r.sentence_view.text);
  // the answer bar stands above the system's bars: the app gives their height as --app-inset-bottom (ParsehPage.setInsets),
  // and env(safe-area-inset-bottom) is 0 in its WebView (lane G: Check sat under Android's gesture bar)
  const barGap = await page.evaluate(async () => { ParsehPage.setInsets({top: 0, right: 0, bottom: 30, left: 0});
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const b = document.querySelector('#btn-check').getBoundingClientRect().bottom; return innerHeight - b; });
  check(barGap >= 30, 'the answer bar stands above the system\'s bars (' + Math.round(barGap) + ' px from the bottom, the bars 30)');
  await page.evaluate(() => ParsehPage.setInsets({top: 0, right: 0, bottom: 0, left: 0}));
  // held sideways (a tablet, or a phone turned) the bar is a column 196 px wide: every button's words inside it
  // (lane G: "+ Add a word" ran out of its cell on a tablet)
  const vp = page.viewportSize();
  await page.setViewportSize({width: 1280, height: 800});
  await sleep(400);
  const spill = await page.evaluate(() => [...document.querySelectorAll('.dk-answerbar .btn')].filter(b => b.getClientRects().length)
    .filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim() + ' ' + b.scrollWidth + '>' + b.clientWidth));
  check(spill.length === 0, 'held sideways, every button of the bar holds its words: ' + JSON.stringify(spill));
  await page.setViewportSize(vp);
  await sleep(300);
  // a word of the sentence the dictionary knows, the pack's or not
  const words = await page.locator('#study-stage [data-wd-sentence] .wd-w').allTextContents();
  const known = ['il', 'Il', 'La', 'la', 'di', 'sul', 'dorme', 'rosso'].find(w => words.includes(w)) || words[0];
  await page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: new RegExp('^' + known + '$')}).first().tap();
  await until(() => page.locator('[data-wd-cloud] [data-wd-entry], [data-wd-cloud] [data-wd-cloud-none]').count(), 8000, 'the cloud');
  const cloud = await page.locator('[data-wd-cloud]').textContent();
  check(/From the (practice pack|dictionary|practice pack and the dictionary) on this device\./.test(cloud),
        `a tap on “${known}” opens its entry from what the device holds, ${Date.now() - t0} ms after the page was asked for: ${cloud}`);
  check(await page.locator('[data-wd-cloud] [data-wd-entry]').count() > 0, 'an entry, not a word nobody knows');
  // Android's back closes the cloud and stays on the exercise (lane G: in the app it left the study page)
  const before = await page.evaluate(() => performance.timeOrigin);
  await dev.back();
  await sleep(600);
  check(await page.locator('[data-wd-cloud]').count() === 0 && await page.evaluate(t => location.pathname.endsWith('/study') &&
        performance.timeOrigin === t, before), 'the back closes the cloud, and the exercise stays');
  await page.evaluate(() => navigator.clipboard.writeText('(nothing)'));
  await page.locator('#study-stage [data-wd-copy]').tap();
  const m = r.sentence_view.marks[0], gap = r.sentence_view.text.slice(0, m[0]) + '___' + r.sentence_view.text.slice(m[0] + m[1]);
  await until(async () => (await page.evaluate(() => navigator.clipboard.readText())) === gap, 5000, 'the sentence on the clipboard');
  check(true, 'Copy the sentence put the sentence with its gap on the clipboard: ' + gap);
  await page.locator('#btn-check').tap();
  await until(() => page.locator('#study-result').isVisible(), 8000, 'the verdict');
  // ONCE ONLY (the owner, a0.8.4): the cloze's cue showed the translation, the answer does not repeat it
  check(await page.locator('#study-stage [data-wd-translation]').count() === 0 &&
        (await page.locator('#study-stage [data-wd-gloss]').textContent()).trim() === r.translation.text,
        'after the answer the translation stays in the cue\'s block, not shown a second time, the computer still silent');
  await page.screenshot({path: (Deno.env.get('WORDS_SHOTS') || dev.run) + '/app-w5-computer-away.png', fullPage: true});

  // WORKSTREAM 7: recall set on the COMPUTER for Italian-English reaches the device with the sync, for that pair only;
  // the device then asks the pair from the translation, its computer silent again
  dev.partnerBack();
  const set2 = await dev.partnerPost('/words/api/settings', {code: 'it', gloss: 'en', changes: {practice: 'recall'}});
  check(set2.status === 200 || (set2.body && set2.body.ok), 'recall chosen for Italian-English on the computer: ' + JSON.stringify(set2).slice(0, 200));
  await dev.devicePost('/settings/api/devices/sync-now', {});
  await until(async () => {
    const s = await page.evaluate(() => fetch('/words/api/state?code=it&gloss=en').then(r => r.json()));
    return s.settings && s.settings.practice === 'recall';
  }, 60000, 'the setting on the device');
  check(true, 'the sync brought the choice to the device');
  const fa = await page.evaluate(() => fetch('/words/api/state?code=fa&gloss=en').then(r => r.json()));
  check(fa.settings.practice === 'door', 'Persian-English on the device keeps the door\'s own way');
  check(dev.partnerAway(), 'the computer stopped again');
  await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'it', gloss: 'en', changes: {direction: 'comprehension'}})}));
  await dev.open('/words/it-en/study');
  const r2 = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'a recall exercise');
  check([2, 9].includes(r2.form) && r2.direction === 'production',
        'in recall the device asks from the translation to Italian, whatever the direction set: form ' + r2.form);
  check(await page.locator('#study-stage [data-wd-gloss]').isVisible(), 'the translation a person wrote is its cue');
  await page.screenshot({path: (Deno.env.get('WORDS_SHOTS') || dev.run) + '/app-w7-recall-computer-away.png', fullPage: true});
} finally {
  try { dev.partnerBack && dev.partnerBack(); } catch (_) {}
  await dev.close();
}
console.log(`app_words_sentence: ${n} passed`);
