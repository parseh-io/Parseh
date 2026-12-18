// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_after.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// AFTER THE ANSWER, THE STUDY PAGE HELPS AS THE READERS DO (a0.8.3; docs/words.md "After the answer"), DRIVEN on the
// REAL hub (tests/words_after_harness.py: the Italian-English pack, an Italian dictionary, a corpus of sentences
// somebody translated), a translator for Italian into English on the computer (the tests' made-up fixedline, which
// runs on the server, registered by PARSEH_TRANSLATORS), with a mouse at 1280x800 and a finger at 390x844:
//
//  G   THE GATE: in the meaning choice, the bank cloze and the typed cloze, before the check nothing of it is in the
//      page -- no live reading's button, no request to the dictionary's door, to a translator or to a job -- and a tap
//      on a word the pack has no entry for opens the tap's short entry, as before; after the check (wrong or right)
//  L   "Translate it on this computer" (its own button), and the line it makes: tagged as a machine's reading, the
//      translator named with where it was made, its own caution sentence; the list of bad sentences never gets it;
//      a pair with no translator here draws no button and says where to get one
//  D   a tap on a word the pack has no entry for (dorme) opens the readers' entries: "The dictionary — not a gloss",
//      dormire, its meaning, the source; the sentences somebody translated holding it, not the exercise's own, the
//      corpus's credit; the word asked (cane) opens the pack's own entry, as before
//  i)  nothing went wrong: no page error, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-wafter-'});
const td = new TextDecoder();
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error(`FAIL: ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
  passed++;
  console.log('  ok', m);
};
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }
function drain(stream, sink) {
  (async () => { const r = stream.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; sink.push(value); } })();
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
const FIXED = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
const FIXED_SAYS = "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.";

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_after_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const log = [];
const PORT = freePort();
const env = Object.assign(Deno.env.toObject(), {PARSEH_TRANSLATORS: root + '/tests/fixtures/translators/fixedline.py'});
const hub = new Deno.Command(PY, {args: ['tests/words_after_harness.py', 'serve', TMP, String(PORT)], cwd: root, env,
                                  stdout: 'piped', stderr: 'piped'}).spawn();
drain(hub.stdout, log); drain(hub.stderr, log);
const B = `http://127.0.0.1:${PORT}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
const errors = [];
function watch(page, label) {
  page.asked = [];
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
  page.on('request', r => { if (/\/words\/api\/(dict|live-)|\/mt\/api\/translate/.test(r.url())) page.asked.push(r.url().replace(B, '')); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
async function api(path, body) {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return {status: r.status, json: await r.json().catch(() => null)};
}
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const verdict = (page, re) => until(() => page.locator('#study-result').textContent().then(t => re.test(t)).catch(() => false), 8000, 'the verdict ' + re);
const old = '2026-01-10T09:00:00+00:00';
const SCHED = {
  mature: (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))}),
  learning: (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'learning', due: '2026-01-11T09:00:00+00:00', step: 1, interval: 0, ease: 2.5, reps: 1, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'new', form: 1, ref: '', trans: ''}))}),
};
SCHED.kept = (head, k) => Object.assign(SCHED.mature(head, k), {form1: {on: true, at: old}});
const schedPath = (pair, key) => `${TMP}/words/${pair}/schedule/${encodeURIComponent(key)}.json`;
async function fresh(pair) { try { await Deno.remove(`${TMP}/words/${pair}/schedule`, {recursive: true}); } catch (_) {} }
async function drawn(pair, key, want, make) {
  const [code, gloss] = pair.split('-');
  await Deno.mkdir(`${TMP}/words/${pair}/schedule`, {recursive: true});
  for (let k = 0; k < 80; k++) {
    if (make) await Deno.writeTextFile(schedPath(pair, key), JSON.stringify(make(key, k)));
    const r = (await api('/words/api/next', {code, gloss, filter: {}})).json;
    if (r && r.unit === key && want(r)) return r;
    if (!make) break;
  }
  throw Error(`FAIL: ${pair} ${key}: the wanted exercise was never drawn`);
}

const bin = Deno.env.get('CHROME_BIN');
let browser, failure;
async function ctxOf(kind) {
  const phone = kind === 'phone';
  const ctx = await browser.newContext(phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true,
                                                hasTouch: true, userAgent: ANDROID} : {viewport: {width: 1280, height: 800}});
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, phone ? 'mobile' : 'browser');
  return ctx;
}
async function study(ctx, pair, label) {
  const page = await ctx.newPage();
  watch(page, label);
  await page.goto(`${B}/words/${pair}/study`);
  await until(() => cur(page), 10000, 'the first exercise of ' + label);
  return page;
}
const press = (page, loc, phone) => phone ? loc.tap() : loc.click();
async function answer(page, r, how, phone) {
  if (r.form === 5) await press(page, page.locator(`#study-stage .ex-option[data-correct="${how === 'right' ? 1 : 0}"]`).first(), phone);
  else if (r.form === 2) await page.locator('#study-stage .ex-typed-input').fill(how === 'right' ? r.sentence_view.text.slice(r.sentence_view.marks[0][0], r.sentence_view.marks[0][0] + r.sentence_view.marks[0][1]) : 'zzz');
  else if (r.form === 1) {
    // the bank: the right word, or another, put in the gap
    const words = await page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button').allTextContents();
    const want = r.sentence_view.text.slice(r.sentence_view.marks[0][0], r.sentence_view.marks[0][0] + r.sentence_view.marks[0][1]);
    const pick = words.findIndex(w => (how === 'right') === (w.trim() === want));
    await press(page, page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button').nth(Math.max(0, pick)), phone);
  }
  await press(page, page.locator('#btn-check'), phone);
  await verdict(page, /^(Not quite|One letter off|Right)/);
}
const cloud = page => page.locator('[data-wd-cloud]');
async function tapWord(page, text, phone) {
  await page.keyboard.press('Escape').catch(() => {});
  await press(page, page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: text}).first(), phone);
  await until(() => cloud(page).count(), 5000, 'the cloud of ' + text);
}

try {
  browser = await chromium.launch({executablePath: bin, headless: true});
  const desk = await ctxOf('desk');
  const phone = await ctxOf('phone');
  const SENT = 'Il cane dorme sul divano rosso.';
  const CASES = [[5, {direction: 'comprehension'}, 'mature', 'wrong'], [5, {direction: 'comprehension'}, 'mature', 'right'],
                 [1, {direction: 'production'}, 'kept', 'wrong'], [2, {direction: 'production'}, 'learning', 'wrong']];
  for (const [form, settings, sch, how] of CASES) {
    await api('/words/api/settings', {code: 'it', gloss: 'en', changes: settings});
    for (const [where, ctx] of (form === 2 ? [['phone', phone], ['computer', desk]] : [['computer', desk], ['phone', phone]])) {
      const isPhone = where === 'phone', label = `form ${form} ${how} (${where})`;
      console.log(label);
      await fresh('it-en');
      const r = await drawn('it-en', 'cane', x => x.form === form && x.sentence_view && x.sentence_view.text === SENT, SCHED[sch]);
      const page = await study(ctx, 'it-en', label);
      eq([(await cur(page)).form, (await cur(page)).sentence_view.text], [form, SENT], `${label}: the exercise drawn`);
      /* ---- G: before the answer ---- */
      await sleep(400);
      eq(await page.locator('[data-wd-live]').count(), 0, `${label}: before the answer, no live reading's button`);
      await tapWord(page, 'dorme', isPhone);
      await until(() => cloud(page).locator('[data-wd-entry]').count(), 5000, 'the short entry');
      eq(await cloud(page).locator('[data-wd-dict], [data-wd-pairs]').count(), 0,
         `${label}: before the answer a tap on dorme opens the tap's short entry, not the readers'`);
      await page.keyboard.press('Escape');
      eq(page.asked, [], `${label}: before the answer nothing is asked of the dictionary's door, a translator or a job`);
      /* ---- after ---- */
      await answer(page, r, how, isPhone);
      const go = page.locator('[data-wd-live-go="here"]');
      await until(() => go.count(), 5000, 'the live reading\'s button');
      eq(await go.textContent(), 'Translate it on this computer', `${label}: after the answer, "Translate it on this computer"`);
      eq(await page.locator('[data-wd-live-go]').count(), 1, `${label}: and no other place offered (no linked computer)`);
      if (isPhone) {
        const h = await go.evaluate(b => b.getBoundingClientRect().height);
        assert(h >= 48, `${label}: a finger's button (${h} px)`);
      }
      await press(page, go, isPhone);
      const line = page.locator('[data-wd-live-line]');
      await until(() => line.count(), 8000, 'the line');
      eq(await line.locator('bdi').textContent(), FIXED, `${label}: the line is the translator's`);
      eq(await line.locator('.wd-machine-tag').textContent(), 'A machine’s reading', `${label}: tagged as a machine's reading`);
      eq(await line.locator('[data-wd-live-by]').textContent(),
         'Made by The made-up translator of the tests on this computer, when you asked.', `${label}: who made it and where`);
      eq(await line.locator('[data-wd-live-warn]').textContent(), FIXED_SAYS, `${label}: its own caution sentence`);
      assert(page.asked.some(u => u === '/mt/api/translate'), `${label}: made through the page's seam`);
      /* ---- D ---- */
      await tapWord(page, 'dorme', isPhone);
      const c = cloud(page);
      await until(() => c.locator('[data-wd-dict]').count(), 5000, 'the readers\' entries');
      eq(await c.locator('.wd-dict-head').first().textContent(), 'The dictionary — not a gloss', `${label}: the readers' heading`);
      eq(await c.locator('[data-wd-dict] .wd-cloud-word').first().textContent(), 'dormire', `${label}: dorme found under dormire`);
      eq(await c.locator('[data-wd-dict] .wd-cloud-means li').first().textContent(), 'to sleep', `${label}: its meaning`);
      const pairs = await c.locator('[data-wd-pair] .wd-pair-src').allTextContents();
      eq(pairs.sort(), ['Il bambino dorme già.', 'Il gatto dorme sul divano.'],
         `${label}: the sentences somebody translated that hold it, not the exercise's own`);
      eq(await c.locator('[data-wd-pairs-src]').textContent(), 'Tatoeba (a fixture) · CC BY 2.0 FR', `${label}: the corpus credited`);
      eq(await c.locator('[data-wd-cloud-add]').count(), 1, `${label}: and Add to my words…`);
      if (form === 5 && how === 'wrong') await shot(page, `d-${where}-cloud`);
      await page.keyboard.press('Escape');
      await press(page, page.locator('#study-stage [data-wd-sentence] [data-wd-asked-open]').first(), isPhone);
      await until(() => cloud(page).locator('[data-wd-entry]').count(), 5000, 'the asked word\'s entry');
      eq([await cloud(page).locator('[data-wd-dict]').count(), await cloud(page).locator('.wd-cloud-from').textContent()],
         [0, `From the practice pack on this computer.`], `${label}: the word asked opens the pack's own entry, as before`);
      await page.keyboard.press('Escape');
      if (form === 2 && !isPhone) {
        // the last case (the sentence goes from the pack): the list of bad sentences never gets the live reading
        await shot(page, 'l-computer-line');
        // the list of bad sentences never gets the live reading
        let sent = null;
        page.on('request', q => { if (/\/words\/api\/block/.test(q.url())) sent = q.postData(); });
        await page.locator('#btn-origin').click();
        await page.locator('[data-bad]').click();
        await until(() => sent, 5000, 'the bad sentence posted');
        assert(!sent.includes(FIXED) && sent.includes('dorme'), 'the bad sentence is posted without the live reading: ' + sent.slice(0, 160));
      }
      await page.close();
    }
  }

  console.log('a pair with no translator here');
  {
    await fresh('fa-en');
    // the new word is drawn (a0.8.5): the pack's other words (tests/words_fixture.py persian) already met, a review
    // due far ahead, so the one new word is سگ, as when the commonest came first
    await Deno.mkdir(`${TMP}/words/fa-en/schedule`, {recursive: true});
    for (const k of ['میکنم', 'گربه', 'موش', 'نان'])
      await Deno.writeTextFile(schedPath('fa-en', k), JSON.stringify({head: k, trans: '', level: 1, rank: 70, introduced: old,
        state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
        history: [{at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}]}));
    await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
    const r = await drawn('fa-en', 'سگ', x => x.form === 5);
    const page = await study(desk, 'fa-en', 'fa-en');
    await answer(page, r, 'wrong', false);
    const none = page.locator('[data-wd-live-none]');
    await until(() => none.count(), 5000, 'the line saying where to get one');
    eq(await none.textContent(), 'No translator reads Persian into English on this computer: Settings → Reading help gets one.',
       'no button, and the page says where to get one');
    eq(await none.locator('a').getAttribute('href'), '/settings/reading-help/', 'with the link');
    eq(await page.locator('[data-wd-live-go]').count(), 0, 'no button');
    // ONCE A SESSION (a0.8.5, the UI review G3): the next answer on this page says nothing more
    let next = null;
    const seqOf = () => page.evaluate(() => ParsehWords.study.seq());
    let seq = await seqOf();
    await page.locator('#btn-next').click();
    for (let k = 0; k < 6 && !next; k++) {
      await until(async () => (await seqOf()) !== seq && await cur(page), 10000, 'the next exercise');
      seq = await seqOf();
      const x = await cur(page);
      if ([1, 2, 5].includes(x.form)) next = x;
      else await page.locator('#btn-skip').click();
    }
    assert(next, 'a second exercise this suite can answer');
    await answer(page, next, 'wrong', false);
    await sleep(1500);
    eq(await none.count(), 0, 'the next answer: the line is not said again in the same session');
    await page.close();
  }

  eq(errors, [], 'i) no page error');
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'i) the checkout\'s config/ as it was');
} catch (e) {
  failure = e;
} finally {
  if (browser) await browser.close();
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status;
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) {
  console.log(log.join('').split('\n').slice(-30).join('\n'));
  console.log(String(failure.stack || failure));
  Deno.exit(1);
}
console.log(`${passed} passed`);
