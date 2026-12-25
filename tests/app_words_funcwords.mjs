// SPDX-License-Identifier: GPL-3.0-or-later
/* A TAPPED WORD SAYS WHAT IT IS IN THIS SENTENCE, IN THE APP (a0.8.5, TODOs/PROMPT-a0.8.5-words-function-words.md D and
   C's tap).

   A REAL install in the app mode (tests/lib/applaunch.mjs), a DEVICE with no computer, NO dictionary and NO analyzer,
   holding the Persian-English pack the real builder made with an analyzer (tests/words_funcwords_harness.py device):
   what the cloud says of the word here comes from the pack alone.  In every form of the app, light and dark:
     - در in «من در خانه هستم.»: "in" marked as the meaning here, "door" under "Elsewhere it also means", "Here: a
       preposition."; the cloud inside the screen; Android's back closes it and the exercise stays;
     - را: "has no translation of its own: it is a particle";
     - «من خوب می دانم که دفتر اینجاست.»: می and دانم each open دانستن, both lit, said to be one form.

     deno run --allow-all tests/app_words_funcwords.mjs        (WORDS_SHOTS=<dir> keeps the pictures) */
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
const HARNESS = 'tests/words_funcwords_harness.py';
const IN_SENT = 'من در خانه هستم.', APART = 'من خوب می دانم که دفتر اینجاست.';
const RA_SENTS = ['من کتاب را خواندم.', 'او نان را خورد.', 'شما کتاب را آوردید.'];
const old = '2026-01-10T09:00:00+00:00';
const mature = (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
  state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
  history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
function fileOf(key) {
  return [...new TextEncoder().encode(key)].map(b => /[A-Za-z0-9]/.test(String.fromCharCode(b)) && b < 128
    ? String.fromCharCode(b) : '%' + b.toString(16).toUpperCase().padStart(2, '0')).join('') + '.json';
}

const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wfw-${crypto.randomUUID().slice(0, 8)}`;
await py([HARNESS, 'device', RUN + '/device']);
const sentsOf = async key => JSON.parse(await py([HARNESS, 'sents', RUN + '/device', 'fa', 'en', key]));
// the card that holds one of `srcs`, a word other than the ones tapped
async function cardOf(srcs, not) {
  for (const k of ['خانه', 'کتاب', 'نان', 'دفتر', 'من', 'او', 'شما']) {
    if (not.includes(k)) continue;
    const s = await sentsOf(k);
    const got = s.find(x => srcs.includes(x.src));
    if (got) return {key: k, src: got.src, sents: s};
  }
  throw Error('FAIL: no card holds any of ' + srcs.join(' | '));
}
const CARDS = {dar: await cardOf([IN_SENT], ['در']), ra: await cardOf(RA_SENTS, ['را']), apart: await cardOf([APART], ['می'])};
const dev = await startDevice({tree: 'empty', partner: false, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN')});
let failure;
try {
  const page = dev.page;
  const api = (path, body) => page.evaluate(([p, b]) => fetch(p, {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(b)}).then(r => r.json()), [path, body]);
  await dev.open('/words/fa-en/');
  async function on(card) {
    const dir = dev.tree + '/words/fa-en';
    try { await Deno.remove(dir + '/schedule', {recursive: true}); } catch (_) {}
    await Deno.mkdir(dir + '/schedule', {recursive: true});
    const refs = {};
    for (const s of card.sents) if (s.src !== card.src) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
    await Deno.writeTextFile(dir + '/blocked.json', JSON.stringify({refs}));
    for (let k = 0; k < 80; k++) {
      await Deno.writeTextFile(dir + '/schedule/' + fileOf(card.key), JSON.stringify(mature(card.key, k)));
      const r = await api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}});
      if (r && r.unit === card.key && (r.sentence_view || {}).text === card.src) return r;
    }
    throw Error('FAIL: no card of ' + card.key + ' was drawn on ' + card.src);
  }
  const word = t => page.locator('#study-stage [data-wd-sentence] .wd-w').filter({hasText: new RegExp('^' + t + '$')}).first();
  async function cloud() {
    await until(() => page.locator('[data-wd-cloud] [data-wd-entry], [data-wd-cloud] [data-wd-cloud-none], [data-wd-cloud] [data-wd-cloud-noown]')
      .first().isVisible(), 8000, 'the cloud');
    await sleep(150);
    return page.evaluate(() => {
      const c = document.querySelector('[data-wd-cloud]'), r = c.getBoundingClientRect();
      const all = sel => [...c.querySelectorAll(sel)].map(x => x.textContent.trim());
      return {first: all(':scope > [data-wd-entry] .wd-cloud-word'), here: all('[data-wd-cloud-here]'),
              elsewhere: all('[data-wd-cloud-elsewhere] li'), role: all('[data-wd-cloud-role]'), one: all('[data-wd-cloud-one]'),
              noown: all('[data-wd-cloud-noown]'), text: c.innerText,
              lit: [...document.querySelectorAll('#study-stage .wd-w.wd-cpd-on')].map(x => x.textContent),
              inside: r.left >= 0 && r.right <= innerWidth + 0.5};
    });
  }
  async function study(card) {
    await on(card);
    await dev.open('/words/fa-en/study');
    const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'the exercise');
    check((r.sentence_view || {}).text === card.src, `the card of ${card.key} on «${card.src}»`);
  }
  async function closeByBack(form) {
    const t = await page.evaluate(() => performance.timeOrigin);
    await dev.back();
    await sleep(400);
    check(await page.locator('[data-wd-cloud]').count() === 0 &&
          await page.evaluate(x => location.pathname.endsWith('/study') && performance.timeOrigin === x, t),
          `${form}: Android's back closes the cloud, the exercise stays`);
  }
  const forms = Object.keys(FORMS);
  for (let i = 0; i < forms.length; i++) {
    const form = forms[i], dark = i % 2 === 1;
    await dev.turn(form);
    const theme = dark ? 'dark' : 'sepia';
    await dev.open('/m/settings/languages/');
    await page.locator(`[data-theme-set=${theme}]`).tap();
    await page.waitForFunction(async t => (await (await fetch('/__prefs')).json()).settings.parseh_theme?.v === t, theme);

    await study(CARDS.dar);
    await word('در').tap();
    let c = await cloud();
    check(c.here.length === 1 && /\bin\b/.test(c.here[0]), `${form}${dark ? ', dark' : ''}: در is "in" here (${c.here})`);
    check(c.elsewhere.some(m => /door/.test(m)), `${form}: "door" elsewhere (${c.elsewhere})`);
    check(c.role.join() === 'Here: a preposition.', `${form}: "Here: a preposition." from the pack, no analyzer here (${c.role})`);
    check(c.inside, `${form}: the cloud inside the screen`);
    check(await page.evaluate(() => document.documentElement.dataset.theme) === theme, `${form}: drawn ${theme}`);
    if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-funcwords-dar-${form}${dark ? '-dark' : ''}.png`}); }
    await closeByBack(form);

    await study(CARDS.ra);
    await word('را').tap();
    c = await cloud();
    check(c.noown.length === 1 && /no translation of its own/.test(c.noown[0]) && /a particle/.test(c.noown[0]),
          `${form}: را has no translation of its own, a particle (${c.noown})`);
    check(c.inside, `${form}: را's cloud inside the screen`);
    await closeByBack(form);

    await study(CARDS.apart);
    for (const piece of ['می', 'دانم']) {
      await word(piece).tap();
      c = await cloud();
      check(c.first[0] === 'دانستن', `${form}: ${piece} opens دانستن first (${c.first})`);
      check(c.lit.sort().join() === ['دانم', 'می'].sort().join(), `${form}: both pieces lit (${c.lit})`);
      check(c.one.length === 1 && c.one[0].includes('می دانم'), `${form}: one form (${c.one})`);
      if (piece === 'می' && SHOTS) await page.screenshot({path: `${SHOTS}/app-funcwords-apart-${form}${dark ? '-dark' : ''}.png`});
      await closeByBack(form);
    }
    check(page.errors.length === 0, `${form}: no page error ${JSON.stringify(page.errors)}`);
  }
} catch (e) {
  failure = e;
} finally {
  await dev.close();
}
if (failure) { console.error(failure.message); Deno.exit(1); }
console.log(`app_words_funcwords: ${n} passed`);
