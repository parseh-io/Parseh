// SPDX-License-Identifier: GPL-3.0-or-later
/* A WORD TAPPED IN A SENTENCE OPENS ITS COMPOUND, IN THE APP (a0.8.5, TODOs/PROMPT-a0.8.5-words-compound-gloss.md).

   A REAL install in the app mode (tests/lib/applaunch.mjs), a DEVICE with no computer and NO dictionary, holding the
   Persian-English pack the real builder made of the owner's sentence (tests/words_cgloss_harness.py device).  In
   every form of the app (phone and tablet, upright, sideways, split, the owner's two tablet widths), light and dark:
     - on «من سه ساعت پیش با شما تماس گرفتم.» a tap on تماس and on گرفتم opens تماس گرفتن first, both words lit, the
       word alone under it, "From the practice pack on this device.", before the answer; the cloud inside the screen;
       Android's back closes it and the exercise stays;
     - a sentence where the pack has no row for the compound: the word alone, and no error.

     deno run --allow-all tests/app_words_cgloss.mjs        (WORDS_SHOTS=<dir> keeps the pictures) */
import { startDevice, FORMS } from './lib/applaunch.mjs';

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
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout);
}
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const OWNER = 'من سه ساعت پیش با شما تماس گرفتم.', REFUSED = 'من دو ساعت پیش با او تماس گرفتم.', CALL = 'تماس گرفتن';
const old = '2026-01-10T09:00:00+00:00';
const mature = (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
  state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
  history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
function fileOf(key) {
  return [...new TextEncoder().encode(key)].map(b => /[A-Za-z0-9]/.test(String.fromCharCode(b)) && b < 128
    ? String.fromCharCode(b) : '%' + b.toString(16).toUpperCase().padStart(2, '0')).join('') + '.json';
}

const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wcg-${crypto.randomUUID().slice(0, 8)}`;
await py(['tests/words_cgloss_harness.py', 'device', RUN + '/device']);
const sents = JSON.parse(await py(['tests/words_cgloss_harness.py', 'sents', RUN + '/device', 'fa', 'en', 'پیش']));
const dev = await startDevice({tree: 'empty', partner: false, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN')});
let failure;
try {
  const page = dev.page;
  const api = (path, body) => page.evaluate(([p, b]) => fetch(p, {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(b)}).then(r => r.json()), [path, body]);
  await dev.open('/words/fa-en/');
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
  // the sentence wanted: every other sentence of پیش blocked, the word mature (the meaning choice)
  async function on(src) {
    const dir = dev.tree + '/words/fa-en';
    await Deno.mkdir(dir + '/schedule', {recursive: true});
    const refs = {};
    for (const s of sents) if (s.src !== src) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
    await Deno.writeTextFile(dir + '/blocked.json', JSON.stringify({refs}));
    for (let k = 0; k < 80; k++) {
      await Deno.writeTextFile(dir + '/schedule/' + fileOf('پیش'), JSON.stringify(mature('پیش', k)));
      const r = await api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}});
      // a card whose options do not name the compound ("call" as a distractor keeps it closed until the answer, C3,
      // by design): the draw may give either
      if (r && r.unit === 'پیش' && r.form === 5 && (r.sentence_view || {}).text === src &&
          (r.compounds || []).every(c => c.before !== false)) return r;
    }
    throw Error('FAIL: the meaning choice of پیش on ' + src + ' was never drawn');
  }
  const word = t => page.locator('#study-stage [data-wd-sentence] .wd-w').filter({hasText: new RegExp('^' + t + '$')}).first();
  async function cloud() {
    await until(() => page.locator('[data-wd-cloud] [data-wd-entry], [data-wd-cloud] [data-wd-cloud-none]').first().isVisible(), 8000, 'the cloud');
    return page.evaluate(() => {
      const c = document.querySelector('[data-wd-cloud]'), r = c.getBoundingClientRect();
      return {first: [...c.querySelectorAll(':scope > [data-wd-entry] .wd-cloud-word')].map(x => x.textContent),
              alone: [...c.querySelectorAll('[data-wd-cloud-alone] .wd-cloud-word')].map(x => x.textContent),
              also: c.querySelectorAll('[data-wd-cloud-also]').length, text: c.innerText,
              lit: [...document.querySelectorAll('#study-stage .wd-w[aria-expanded="true"]')].map(x => x.textContent),
              inside: r.left >= 0 && r.right <= innerWidth + 0.5};
    });
  }
  const forms = Object.keys(FORMS);
  for (let i = 0; i < forms.length; i++) {
    const form = forms[i], dark = i % 2 === 1;
    await dev.turn(form);
    // the app draws its own theme (sepia unless chosen), whatever the system says: choose it where a person does
    const theme = dark ? 'dark' : 'sepia';
    await dev.open('/m/settings/languages/');
    await page.locator(`[data-theme-set=${theme}]`).tap();
    await page.waitForFunction(async t => (await (await fetch('/__prefs')).json()).settings.parseh_theme?.v === t, theme);
    await on(OWNER);
    await dev.open('/words/fa-en/study');
    const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'the exercise');
    check((r.sentence_view || {}).text === OWNER && (r.compounds || []).map(c => c.key).join() === CALL,
          `${form}${dark ? ', dark' : ''}: the owner's sentence, with its compound`);
    for (const piece of ['تماس', 'گرفتم']) {
      await word(piece).tap();
      const c = await cloud();
      check(c.first.join() === CALL, `${form}: ${piece} opens تماس گرفتن first (${c.first})`);
      check(c.lit.sort().join() === ['تماس', 'گرفتم'].sort().join(), `${form}: both words lit (${c.lit})`);
      check(c.alone.join() === (piece === 'تماس' ? 'تماس' : 'گرفتن'), `${form}: the word alone under it (${c.alone})`);
      check(/From the practice pack on this device\./.test(c.text) && !/اندازه/.test(c.text), `${form}: from the device's pack, never اندازه گرفتن`);
      check(c.inside, `${form}: the cloud inside the screen`);
      check(await page.evaluate(() => document.documentElement.dataset.theme) === theme, `${form}: drawn ${theme}`);
      // a cloud taller than what is left of a sideways screen is reached by scrolling the page: its last button too
      const add = page.locator('[data-wd-cloud] button').filter({hasText: 'Add to my words'}).first();
      await add.scrollIntoViewIfNeeded();
      check(await add.evaluate(b => { const r = b.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight + 0.5; }),
            `${form}: "Add to my words…" reached by scrolling`);
      if (piece === 'گرفتم' && SHOTS) {
        await Deno.mkdir(SHOTS, {recursive: true});
        await page.screenshot({path: `${SHOTS}/app-${form}${dark ? '-dark' : ''}.png`});
      }
      const t = await page.evaluate(() => performance.timeOrigin);
      await dev.back();
      await sleep(400);
      check(await page.locator('[data-wd-cloud]').count() === 0 &&
            await page.evaluate(x => location.pathname.endsWith('/study') && performance.timeOrigin === x, t),
            `${form}: Android's back closes the cloud, the exercise stays`);
    }
    check(page.errors.length === 0, `${form}: no page error ${JSON.stringify(page.errors)}`);
  }
  // a compound the pack has no row for, and no dictionary on the device: the word alone, no error
  await dev.turn('phone');
  await page.emulateMedia({colorScheme: 'light'});
  await on(REFUSED);
  await dev.open('/words/fa-en/study');
  await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'the exercise');
  await word('تماس').tap();
  const c = await cloud();
  check(c.first.join() === 'تماس' && c.also === 0 && c.alone.length === 0, `no row, no dictionary: تماس alone (${c.first})`);
  check(page.errors.length === 0, 'no page error');
} catch (e) {
  failure = e;
} finally {
  await dev.close();
}
if (failure) { console.error(failure.message); Deno.exit(1); }
console.log(`app_words_cgloss: ${n} passed`);
