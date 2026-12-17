// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_sentence.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE EXERCISE'S SENTENCE ON THE WORDS STUDY PAGE (a0.8.1, lane D), DRIVEN on the REAL hub
// (tests/words_sentence_harness.py: tests/words_harness.py's tree, with English glossed in Persian and in Italian, a
// Japanese pack, and dictionaries that know the short words the packs leave out), with a mouse at 1280x800 and a
// finger at 390x844:
//
//  W4  in every form (meaning choice, bank cloze, typed cloze, build the sentence, the full sentence), Persian-English,
//      Italian-English and English-Persian: the question, the sentence and its translation are blocks of their own,
//      each with its `lang` and `dir`, and the question holds neither; a cloze's cue (a sentence nobody translated)
//      the same.  After the check, right or wrong, the sentence's translation as a person wrote it is in the
//      exercise, in the decks' explanation block (.ex-explanation), in its language and direction; before the check
//      of a meaning choice it is nowhere in the page; a sentence with no translation shows none
//  W5  a tap on a word of the sentence opens a cloud with its entry -- the practice pack's, the dictionary's for a
//      short word the pack leaves out (sul), an inflected form under its headword (dorme: dormire), a Japanese word
//      inside its unspaced sentence; a word nobody knows says so -- and the whole sentence is never lit; before the
//      check the word asked does not open; after it, it does; a tap is no hint (a right answer stays Right);
//      "Copy the sentence" puts exactly the sentence on the clipboard (a cloze's with its gap before the answer,
//      whole after it), read back from the clipboard; "Copy the translation" its translation
//  W6  "Types of exercise" on the pair's page: a box per type, all ticked but Build; what a choice leaves out said
//      before it is kept; the last box cannot be unticked and the menu says why; the choice is the pair's; the study
//      page then asks nothing of an unticked type
//  W7  recall on English glossed in Italian: "How this pair is practised" and what recall reaches per level; a new
//      word in the typed cloze; the recall card -- the Italian shown, an English sentence typed or not, the answer
//      with the word marked, the word found (ran, inflected) or not said truly, the person's grade written; a
//      Persian prompt right to left; another pair keeps its way; switching back loses nothing
//  i)  nothing went wrong: no page error, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-wsent-'});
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

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_sentence_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/words_sentence_harness.py', 'serve', TMP, String(PORT)], cwd: root,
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
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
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
// a word kept on the bank cloze (wordstore.keep_on_form1): asked as form 1 at every stage, whichever word the curriculum
// would have brought first
SCHED.kept = (head, k) => Object.assign(SCHED.mature(head, k), {form1: {on: true, at: old}});
const schedPath = (pair, key) => `${TMP}/words/${pair}/schedule/${encodeURIComponent(key)}.json`;
// a pair's words folder emptied: each case starts from a pair with no schedule
async function fresh(pair) { try { await Deno.remove(`${TMP}/words/${pair}/schedule`, {recursive: true}); } catch (_) {} }
// THE FORM WANTED, DRAWN: the draw is seeded by the word, the (fixed) day and the answers behind it, so the
// schedule is written with more answers behind it until the server's own `next` gives what is wanted.  A NEW word
// (a0.8.5: the next new word is drawn too, seeded by the day and the pair's answers) has no schedule to write: `other`
// names another word, written as a review due far ahead with k answers behind it, which moves the pair's seed
const LATER = (head, k) => Object.assign(SCHED.mature(head, k + 1), {state: Object.assign(SCHED.mature(head, 0).state,
  {due: '2099-01-01T09:00:00+00:00'})});
async function drawn(pair, key, want, make, other) {
  const [code, gloss] = pair.split('-');
  await Deno.mkdir(`${TMP}/words/${pair}/schedule`, {recursive: true});
  for (let k = 0; k < 60; k++) {
    if (make) await Deno.writeTextFile(schedPath(pair, key), JSON.stringify(make(key, k)));
    if (other) await Deno.writeTextFile(schedPath(pair, other), JSON.stringify(LATER(other, k)));
    const r = (await api('/words/api/next', {code, gloss, filter: {}})).json;
    if (r && r.unit === key && want(r)) return r;
    if (!make && !other) break;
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
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], {origin: B});
  return ctx;
}
async function study(ctx, pair, label) {
  const page = await ctx.newPage();
  watch(page, label);
  await page.goto(`${B}/words/${pair}/study`);
  await until(() => cur(page), 10000, 'the first exercise of ' + label);
  return page;
}
// WHAT THE PAGE HOLDS, read from it: the question, the blocks, and whether the translation is in it at all
const blocks = page => page.evaluate(() => {
  const ex = document.querySelector('#study-stage .exercise'), r = ParsehWords.study.current();
  const attrs = x => x && {lang: x.getAttribute('lang'), dir: x.getAttribute('dir'), text: x.textContent.replace(/\s+/g, ' ').trim()};
  const sb = ex.querySelector('[data-wd-sentence]'), gb = ex.querySelector('[data-wd-gloss], [data-wd-cue]');
  const tr = ex.querySelector('[data-wd-translation]');
  return {prompt: (ex.querySelector('.ex-prompt') || {}).textContent || '', sentence: attrs(sb), gloss: attrs(gb),
          nested: !!(sb && gb && (sb.contains(gb) || gb.contains(sb))),
          inPage: !!(r.translation && document.documentElement.innerHTML.includes(r.translation.text)),
          translation: tr && Object.assign(attrs(tr), {shown: !tr.hidden && tr.getBoundingClientRect().height > 0,
                                                       block: tr.classList.contains('ex-explanation'), inEx: ex.contains(tr)}),
          copy: [...document.querySelectorAll('#study-stage [data-wd-copyrow] button')].map(b => b.textContent)};
});
const clip = page => page.evaluate(() => navigator.clipboard.readText());
async function copied(page, sel, want, what) {
  await page.keyboard.press('Escape');            // a cloud open over the button is closed first, as a person would
  await page.evaluate(() => navigator.clipboard.writeText('(nothing)'));
  await page.locator(`#study-stage ${sel}`).click();
  await until(async () => (await clip(page)) === want, 5000, what + ' on the clipboard: ' + JSON.stringify(want));
  eq(await clip(page), want, what + ', read back from the clipboard');
}
// a wrong answer, whatever the form
async function answerWrong(page, r) {
  if (r.form === 5) await page.locator('#study-stage .ex-option[data-correct="0"]').first().click();
  else if (r.form === 2) await page.locator('#study-stage .ex-typed-input').fill('zzz');
  else if (r.form === 4) await page.locator('#study-stage .ex-translate-input').fill('zzz');
  await page.locator('#btn-check').click();
  if (r.form === 4) await until(() => page.locator('#rating-bar').isVisible(), 8000, 'the ratings of the full sentence');
  else await verdict(page, /^(Not quite|One letter off|Right)/);
}
const OTHER = {'fa-en': 'نان', 'en-fa': 'bread', 'ja-en': 'パン'};     // a word of the pair that is not the one asked, to move the seed
const TARGET = {fa: /[؀-ۿ]/, it: /\b(il|la|cane|dorme|banca|cani)\b/i, en: /\b(dog|sleeps|sofa)\b/};

try {
  browser = await chromium.launch({executablePath: bin, headless: true});
  const desk = await ctxOf('desk');
  const phone = await ctxOf('phone');

  /* ---------------- W4: every form, three pairs ---------------- */
  console.log('W4  the sentence, the question and the translation, each a block of its own');
  const CASES = [
    // pair, word, form, settings, schedule, extra condition, how it is answered
    ['fa-en', 'سگ', 5, {direction: 'comprehension'}, null, 'right'],
    ['fa-en', 'سگ', 1, {direction: 'production'}, null, 'wrong'],
    ['fa-en', 'سگ', 2, {direction: 'production'}, 'learning', 'wrong'],
    ['it-en', 'cane', 5, {direction: 'comprehension'}, 'mature', 'wrong'],
    ['it-en', 'cane', 1, {direction: 'production'}, 'kept', 'wrong'],
    ['it-en', 'cane', 2, {direction: 'production'}, 'learning', 'wrong'],
    ['it-en', 'cane', 3, {direction: 'production', build_sentence: true, typed: false}, 'mature', 'wrong'],
    ['it-en', 'cane', 4, {direction: 'production', build_sentence: false, typed: true}, 'mature', 'wrong'],
    ['en-fa', 'dog', 5, {direction: 'comprehension'}, null, 'wrong'],
    ['en-fa', 'dog', 1, {direction: 'production'}, null, 'wrong'],
  ];
  for (const [pair, key, form, settings, sch, how] of CASES) {
    const [code, gloss] = pair.split('-');
    await api('/words/api/settings', {code, gloss, changes: Object.assign({build_sentence: null, typed: null}, settings)});
    const label = `${pair} form ${form}`;
    for (const [where, ctx] of [['computer', desk], ['phone', phone]]) {
      // drawn afresh for each: an answer on the computer moved the word on
      await fresh(pair);
      // a new word (no schedule): another word of the pair moves the seed until the draw names it (a0.8.5)
      const r = await drawn(pair, key, x => x.form === form, sch && SCHED[sch], sch ? null : OTHER[pair]);
      const page = await study(ctx, pair, label + ' ' + where);
      eq([(await cur(page)).unit, (await cur(page)).form], [key, form], `${label} (${where}): the page draws the form the server drew`);
      const b = await blocks(page);
      const sv = r.sentence_view, tr = r.translation;
      assert(sv && tr, `${label}: the exercise carries its sentence and the translation a person wrote`);
      if ([1, 2, 5].includes(form)) {
        eq([b.sentence && b.sentence.lang, b.sentence && b.sentence.dir], [sv.lang, sv.dir],
           `${label} (${where}): the sentence is a block of its own, in its language and direction`);
        const plain = sv.text.slice(sv.marks[0][0] + sv.marks[0][1]).trim().split(' ').slice(-1)[0];
        assert(b.sentence.text.includes(plain), `${label} (${where}): the block holds the sentence (“${plain}”)`);
      } else eq(b.sentence, null, `${label} (${where}): the sentence is not in the page before the answer (it is the answer)`);
      assert(!TARGET[code].test(b.prompt), `${label} (${where}): the question holds no word of the language learned: “${b.prompt}”`);
      assert(!b.prompt.includes(tr.text.slice(0, 12)), `${label} (${where}): nor the translation`);
      if ([1, 2, 3, 4].includes(form)) {
        eq([b.gloss && b.gloss.lang, b.gloss && b.gloss.dir], [tr.lang, tr.dir],
           `${label} (${where}): the translation is the question's cue, a block of its own in its language and direction`);
        eq(b.gloss.text, tr.text, `${label} (${where}): and it is the translation, whole`);
        assert(!b.nested, `${label} (${where}): the two blocks are apart`);
      } else {
        eq(b.inPage, false, `${label} (${where}): before the answer the translation is nowhere in the page`);
      }
      eq(b.translation, null, `${label} (${where}): no translation block before the answer`);
      await shot(page, `w4-${pair}-form${form}-${where}-before`);
      if (where === 'computer' || form === 5) {
        if (how === 'right' && form === 5) {
          await page.locator('#study-stage .ex-option[data-correct="1"]').click();
          await page.locator('#btn-check').click();
          await verdict(page, /^Right/);
        } else await answerWrong(page, r);
        const a = await blocks(page);
        if ([1, 2, 3, 4].includes(form)) {
          // ONCE ONLY (the owner, a0.8.4): the cue already showed the translation, the answer does not repeat it
          eq(a.translation, null, `${label} (${where}): after a ${how} answer the translation is not shown a second time`);
          eq(a.gloss && a.gloss.text, tr.text, `${label} (${where}): the cue's block still shows it`);
        } else {
          assert(a.translation && a.translation.shown && a.translation.block && a.translation.inEx,
                 `${label} (${where}): after a ${how} answer the translation is shown, in the decks' explanation block, in the exercise`);
          eq([a.translation.text, a.translation.lang, a.translation.dir], [tr.text, tr.lang, tr.dir],
             `${label} (${where}): the whole translation, in its language and direction`);
        }
        if ([3, 4].includes(form)) {
          eq([a.sentence && a.sentence.text, a.sentence && a.sentence.lang, a.sentence && a.sentence.dir], [sv.text, sv.lang, sv.dir],
             `${label} (${where}): after the answer the sentence is a block of its own`);
          const marked = await page.locator('#study-stage [data-wd-sentence] .wd-asked').allTextContents();
          eq(marked, sv.marks.map(m => sv.text.slice(m[0], m[0] + m[1])), `${label}: with the card's word marked`);
        }
        if (form !== 4) {
          const res = await page.evaluate(() => { const a = document.querySelector('#study-result [data-wd-answer]');
            return a ? {lang: a.lang, dir: a.dir} : null; });
          if (how !== 'right') eq(res, {lang: r.judge_lang, dir: r.judge_lang === 'fa' ? 'rtl' : 'ltr'},
                                  `${label}: the answer said after a wrong one is a line of its own, in its language`);
        }
        await shot(page, `w4-${pair}-form${form}-${where}-after`);
      }
      await page.close();
    }
  }

  // a sentence nobody translated: its cue is a block of its own; after the answer no translation is shown
  {
    await fresh('en-it');
    await api('/words/api/settings', {code: 'en', gloss: 'it', changes: {direction: 'production'}});
    const r = await drawn('en-it', 'window', x => x.form === 1 || x.form === 2, SCHED.mature);
    eq(r.translation, null, 'a sentence with no translation carries none');
    const page = await study(desk, 'en-it', 'solo');
    const b = await blocks(page);
    eq([b.gloss && b.gloss.lang, b.gloss && b.gloss.dir], ['it', 'ltr'], 'its cue (the word\'s meaning) is a block of its own, in Italian');
    assert(!/finestra/.test(b.prompt), 'and the question does not hold it: “' + b.prompt + '”');
    await answerWrong(page, r);
    eq((await blocks(page)).translation, null, 'after the answer: no translation, none made up');
    await page.close();
    await fresh('en-it');
  }

  /* ---------------- W5: a tap on a word, the copy buttons ---------------- */
  console.log('W5  a tap on a word opens its entry; the copy buttons');
  await fresh('fa-en');
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
  {
    // THE OWNER'S CASE: Persian, the meaning choice, on a phone: a tap on a black word opens its entry
    const r = await drawn('fa-en', 'سگ', x => x.form === 5 && /خانه/.test(x.sentence_view.text), null, 'نان');
    const page = await study(phone, 'fa-en', 'owner\'s case');
    const w = page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: 'خانه'});
    await w.tap();
    const cloud = page.locator('[data-wd-cloud]');
    await until(() => cloud.locator('[data-wd-entry]').count(), 5000, 'the cloud\'s entry');
    eq(await cloud.locator('.wd-cloud-word').first().textContent(), 'خانه', 'a tap on a black word opens its entry: the headword');
    eq(await cloud.locator('.wd-cloud-means li').first().textContent(), 'a word', 'with its meaning, from the dictionary on this computer');
    eq(await cloud.locator('.wd-cloud-word').first().getAttribute('dir'), 'rtl', 'the headword right to left');
    const lit = await page.evaluate(() => {
      const run = document.querySelector('#study-stage [data-wd-sentence] .fa');
      return getComputedStyle(run).backgroundColor;
    });
    assert(/rgba\(0, 0, 0, 0\)|transparent/.test(lit), 'the whole sentence is not lit by the tap (' + lit + ')');
    eq(await page.evaluate(() => String(getSelection())), '', 'nor selected');
    await shot(page, 'w5-fa-en-form5-phone-cloud');
    // a tap elsewhere closes it
    await page.locator('#study-stage .ex-kicker').tap();
    await until(async () => !(await cloud.count()), 3000, 'the cloud closed');
    assert(true, 'a tap elsewhere closes it');
    // the word asked does not open before the answer: it is no control, and the server refuses it anyway
    eq(await page.locator('#study-stage [data-wd-sentence] .seg-colour.wd-w, #study-stage [data-wd-sentence] .seg-colour[data-wd-asked-open]').count(), 0,
       'before the answer the word asked does not open');
    await page.locator('#study-stage [data-wd-sentence] .seg-colour').tap();
    await until(() => cloud.count(), 3000, 'the asked word\'s cloud');
    eq([await cloud.locator('[data-wd-entry]').count(), await cloud.locator('[data-wd-cloud-closed]').textContent()],
       [0, 'This is the word the exercise asks: it opens after the answer.'],
       'a tap on it says so, and opens no entry (nor a neighbour\'s, where a finger\'s tap used to be moved to)');
    await page.locator('#study-stage .ex-kicker').tap();
    eq((await api('/words/api/look', {code: 'fa', gloss: 'en', text: 'سگ', closed: 'سگ'})).json.state, 'closed',
       'the server refuses the word asked while it is open, by any of its forms');
    // copy: the meaning choice shows the sentence whole before the answer
    await copied(page, '[data-wd-copy]', r.sentence_view.text, 'Copy the sentence (a meaning choice, before the answer: the sentence as shown)');
    // a tap is no hint: the right answer is Right
    await page.locator('#study-stage .ex-option[data-correct="1"]').tap();
    await page.locator('#btn-check').tap();
    await verdict(page, /^Right\./);
    assert(!/after the hint/.test(await page.locator('#study-result').textContent()), 'the taps counted as no hint: Right');
    await page.locator('#study-stage [data-wd-sentence] .seg-colour').tap();
    await until(() => cloud.locator('[data-wd-entry]').count(), 5000, 'the asked word\'s entry after the answer');
    eq(await cloud.locator('.wd-cloud-word').first().textContent(), 'سگ', 'after the answer the word asked opens too');
    eq(await cloud.locator('.wd-cloud-means li').first().textContent(), 'dog', 'with the pack\'s meaning');
    await shot(page, 'w5-fa-en-form5-phone-after');
    await copied(page, '[data-wd-copy-tr]', r.translation.text, 'Copy the translation');
    await page.close();
  }
  {
    // ITALIAN, THE BANK CLOZE, on the computer: the short words the pack leaves out, an inflected form, the gap copied
    await fresh('it-en');
    await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'production', build_sentence: null, typed: null}});
    const r = await drawn('it-en', 'cane', x => x.form === 1 && /dorme sul/.test(x.sentence_view.text), SCHED.kept);
    const page = await study(desk, 'it-en', 'it cloze');
    const open = async (word, head, mean, what) => {
      await page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: new RegExp('^' + word + '$')}).click();
      const cloud = page.locator('[data-wd-cloud]');
      await until(() => cloud.locator('[data-wd-entry], [data-wd-cloud-none]').count(), 5000, 'the cloud of ' + word);
      eq([await cloud.locator('.wd-cloud-word').first().textContent(), await cloud.locator('.wd-cloud-means li').first().textContent()],
         [head, mean], what);
      return cloud;
    };
    // THE WHOLE SENTENCE WAS LIT: the renderer's hover on a run of the language learned (.sheet .fa:hover), which a touch
    // screen keeps after a tap.  Now only the word under the pointer is
    await page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: /^sul$/}).hover();
    const bg = await page.evaluate(() => [document.querySelector('#study-stage [data-wd-sentence] .fa'),
      [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w')].find(w => w.textContent === 'sul')]
      .map(x => getComputedStyle(x).backgroundColor));
    assert(/rgba\(0, 0, 0, 0\)/.test(bg[0]) && !/rgba\(0, 0, 0, 0\)/.test(bg[1]),
           'the pointer on a word lights that word, not the whole sentence: ' + JSON.stringify(bg));
    await open('sul', 'su', 'on', 'a short common word the pack leaves out opens from the dictionary (sul: su, on)');
    await open('dorme', 'dormire', 'to sleep', 'an inflected form opens under its headword (dorme: dormire)');
    const c = await open('rosso', 'rosso', 'red', 'a word of the dictionary (rosso: red)');
    eq(await c.locator('[data-wd-cloud-add]').textContent(), 'Add to my words…', 'the cloud offers the door\'s own Add a word');
    await shot(page, 'w5-it-en-form1-computer-cloud');
    await c.locator('[data-wd-cloud-add]').click();
    await until(() => page.locator('.wd-sheet [data-add-found] .wd-chip, .wd-sheet [data-add-found] [data-add-go]').count(), 5000, 'Add a word, looked up');
    eq(await page.locator('.wd-sheet [data-add-q]').inputValue(), 'rosso', 'which opens on that word, looked up');
    await page.keyboard.press('Escape');
    eq(await page.locator('#study-stage [data-wd-sentence] .ex-blank.wd-w').count(), 0, 'the gap is no control before the answer');
    await copied(page, '[data-wd-copy]', 'Il ___ dorme sul divano rosso.', 'Copy the sentence in a cloze before the answer: the sentence with its gap');
    await answerWrong(page, r);
    await copied(page, '[data-wd-copy]', 'Il cane dorme sul divano rosso.', 'after the answer: the sentence whole');
    // the answer locked, the sentence still read: its words open, and so does the gap, now the card's word
    await open('rosso', 'rosso', 'red', 'after the answer the cloze\'s words still open (the line is not inert)');
    await page.keyboard.press('Escape');
    await page.locator('#study-stage [data-wd-sentence] .ex-blank').click();
    await until(() => page.locator('[data-wd-cloud] [data-wd-entry]').count(), 5000, 'the gap\'s cloud');
    eq(await page.locator('[data-wd-cloud] .wd-cloud-word').first().textContent(), 'cane', 'and the gap opens the word asked');
    eq(await page.locator('#study-stage .ex-bank').evaluate(b => b.inert || !!b.closest('[inert]')), true, 'while the bank stays locked');
    await page.close();
  }
  {
    // A WORD NOBODY KNOWS says so; a full sentence's copy waits for the answer
    await fresh('it-en');
    await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'production', build_sentence: false, typed: true}});
    const r = await drawn('it-en', 'cane', x => x.form === 4, SCHED.mature);
    const page = await study(desk, 'it-en', 'it full');
    eq((await blocks(page)).copy, [], 'the full sentence: no copy button before the answer (the sentence is the answer)');
    await answerWrong(page, r);
    eq((await blocks(page)).copy, ['Copy the sentence', 'Copy the translation'], 'after it, Copy the sentence and Copy the translation');
    await copied(page, '[data-wd-copy]', r.sentence_view.text, 'the full sentence copied after the answer');
    const unknown = r.sentence_view.text.split(' ').find(x => /^(abbaiano|tutta|notte\.?|chiude)$/.test(x)) || '';
    if (unknown) {
      await page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: new RegExp('^' + unknown.replace('.', '') + '$')}).click();
      await until(() => page.locator('[data-wd-cloud-none]').count(), 5000, 'the cloud of a word nobody knows');
      eq(await page.locator('[data-wd-cloud-none]').textContent(), 'Neither the practice pack nor the dictionary knows this word.',
         'a word nothing knows says so in the cloud');
    }
    await page.close();
  }
  {
    // JAPANESE: a word inside its unspaced sentence
    await fresh('ja-en');
    await api('/words/api/settings', {code: 'ja', gloss: 'en', changes: {direction: 'comprehension'}});
    await drawn('ja-en', '犬', x => x.form === 5, null, OTHER['ja-en']);
    const page = await study(phone, 'ja-en', 'ja');
    // (庭 is the sentence's harder word, with its own button: the particle は is a word the pack never teaches)
    const w = page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: /^は$/});
    eq(await w.count(), 1, 'Japanese: は is a word of its own inside 犬は庭で寝ています。');
    await w.tap();
    await until(() => page.locator('[data-wd-cloud] [data-wd-entry]').count(), 5000, 'the cloud of は');
    eq(await page.locator('[data-wd-cloud] .wd-cloud-means li').first().textContent(), 'topic marker', 'and opens its entry from the dictionary');
    await shot(page, 'w5-ja-en-form5-phone-cloud');
    await page.close();
  }

  // ---------------------------------------------------------------- W6 the types of exercise
  {
    const state = async (c = 'it', g = 'en') => (await api(`/words/api/state?code=${c}&gloss=${g}`)).json;
    eq((await state()).settings.types_off, [], 'W6: every type ticked by default');
    for (const [ctx, label] of [[desk, 'desk'], [phone, 'phone']]) {
      const page = await ctx.newPage();
      watch(page, 'types ' + label);
      await page.goto(`${B}/words/it-en/`);
      await page.waitForSelector('[data-wd-types]');
      await page.locator('[data-wd-types] > summary').click();
      const rows = await page.locator('[data-wd-types] [data-type]').evaluateAll(ls => ls.map(l => ({
        id: l.getAttribute('data-type'), on: l.querySelector('input').checked, name: l.querySelector('b').textContent,
        says: l.querySelector('small').textContent, h: Math.round(l.getBoundingClientRect().height)})));
      eq(rows.map(r => r.id), ['meaning', 'bank', 'typed', 'build', 'whole', 'word', 'word_meaning', 'picture_word',
                               'picture_choice', 'picture_name', 'match', 'match_pictures'],
         `W6 ${label}: "Types of exercise", a box per type (a0.8.1's two lines of the match last)`);
      eq(rows.filter(r => !r.on).map(r => r.id), ['build'], `W6 ${label}: all ticked but "Build the sentence", off as the door had it`);
      assert(rows.every(r => r.name && r.says && r.h >= 44), `W6 ${label}: each with its name and what it is, the row 44 px or more`);
      eq(await page.locator('.wd-settings [data-setting="build_sentence"], .wd-settings [data-setting="full_sentence"]').count(), 0,
         `W6 ${label}: the two rows are no longer in "Settings of this pair" (one place for a type)`);
      if (label === 'phone') { await shot(page, 'w6-types-phone'); await page.close(); continue; }
      // the word alone unticked (its two types and the pictures'): what it leaves out is said (the words with no
      // sentence), and nothing is saved before the choice is kept
      for (const id of ['word', 'word_meaning', 'picture_word', 'picture_choice', 'picture_name'])
        await page.locator(`[data-wd-types] [data-type="${id}"] input`).click();
      const want = (await api('/words/api/types-check', {code: 'it', gloss: 'en',
        off: ['build', 'word', 'word_meaning', 'picture_word', 'picture_choice', 'picture_name']})).json;
      await until(() => page.locator('[data-wd-types-says][data-left-out]').count(), 5000, 'the count');
      const says = await page.locator('[data-wd-types-says]').textContent();
      assert(want.left_out > 0 && says.startsWith(`This leaves out ${want.left_out} word`) && says.includes(` of ${want.of}`),
             'W6: before it is kept, the menu says how many words the choice leaves out: ' + says);
      eq((await state()).settings.types_off, [], 'W6: and nothing is saved yet');
      await shot(page, 'w6-types-desk-count');
      await page.locator('[data-wd-types-save]').click();
      await until(async () => (await state()).settings.types_off.length === 5, 5000, 'the choice saved');
      eq((await state()).settings.types_off, ['word', 'word_meaning', 'picture_word', 'picture_choice', 'picture_name'], 'W6: "Keep this choice" saves it for the pair');
      eq((await state('fa', 'en')).settings.types_off, [], 'W6: another pair keeps its own (every type ticked)');
      // every box but one unticked: the last cannot be, and the menu says why
      for (const id of ['meaning', 'bank', 'whole'])
        await page.locator(`[data-wd-types] [data-type="${id}"] input`).click();
      const last = page.locator('[data-wd-types] [data-type="typed"] input');
      eq(await last.isDisabled(), true, 'W6: the last ticked box cannot be unticked');
      await last.click({force: true});
      eq(await last.isChecked(), true, 'W6: a click on it leaves it ticked');
      eq(await page.locator('[data-wd-types-last]').textContent(), 'One type stays ticked: with none, no word could be asked.',
         'W6: and the menu says why');
      assert(await page.locator('[data-wd-types-last]').isVisible(), 'W6: where it can be read');
      await shot(page, 'w6-types-desk-last');
      eq((await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {types_off: ['meaning', 'bank', 'typed', 'word',
         'word_meaning', 'picture_word', 'picture_choice', 'picture_name'], full_sentence: false}})).status, 400,
         'W6: the server refuses it too');
      await page.locator('[data-wd-types-undo]').click();
      eq(await page.locator('[data-wd-types] [data-type] input:checked').count(), 6, 'W6: "Put it back" puts back what was kept (and the match\'s two lines)');
      eq(await page.locator('[data-wd-types-last]').isVisible(), false, 'W6: and the line goes');
      // the study page asks nothing of an unticked type: only "Type the missing word" ticked
      await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {types_off: ['meaning', 'bank', 'word', 'word_meaning',
        'picture_word', 'picture_choice', 'picture_name', 'match', 'match_pictures'], full_sentence: false, build_sentence: false, direction: 'production'}});
      await fresh('it-en');
      const st = await study(desk, 'it-en', 'types study');
      const got = [];
      for (let i = 0; i < 4; i++) {
        const r = await cur(st);
        got.push(r.form);
        await st.locator('#btn-skip').click();
        await until(async () => { const n = await cur(st); return n && n !== r && n.unit !== r.unit; }, 5000, 'the next word').catch(() => null);
      }
      eq([...new Set(got)], [2], 'W6: with only "Type the missing word" ticked, a new word is typed in its sentence, never chosen: ' + got);
      await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {types_off: null, full_sentence: null, build_sentence: null, direction: null}});
      await st.close();
      await page.close();
    }
  }

  // ---------------------------------------------------------------- W7 recall, per pair (the owner's case: English glossed in Italian)
  {
    const state = async (c, g) => (await api(`/words/api/state?code=${c}&gloss=${g}`)).json;
    eq((await state('en', 'it')).settings.practice, 'door', 'W7: a pair is practised the door\'s own way until it is changed');
    await fresh('en-it');
    const page = await desk.newPage();
    watch(page, 'recall pair');
    await page.goto(`${B}/words/en-it/`);
    await page.waitForSelector('[data-wd-practice]');
    eq(await page.locator('[data-wd-practice] [data-practice]').evaluateAll(ls => ls.map(l => [l.getAttribute('data-practice'),
       l.querySelector('input').checked, !!l.querySelector('small').textContent])), [['door', true, true], ['recall', false, true]],
       'W7: "How this pair is practised": the door\'s own way (chosen) and recall, each with what it is for');
    eq(await page.locator('[data-wd-reach] li').evaluateAll(ls => ls.map(l => l.textContent)),
       ['Level 1: 2 of 5 words cannot be practised for recall: no translated sentence.'],
       'W7: the pair\'s page says how much of each level recall can reach');
    await page.locator('[data-practice="recall"] input').check();
    await until(async () => (await state('en', 'it')).settings.practice === 'recall', 5000, 'recall saved');
    eq((await state('it', 'en')).settings.practice, 'door', 'W7: another pair keeps its own way');
    await page.waitForSelector('[data-wd-types-recall]', {state: 'attached'});
    assert(true, 'W7: the types menu says recall asks its own two, and keeps the door\'s choice for later');
    await shot(page, 'w7-practice-desk');
    await page.close();
    // a new word: the typed cloze, the Italian translation its cue
    const st = await study(desk, 'en-it', 'recall study');
    let r = await cur(st);
    assert(r.form === 2 && ['run', 'table', 'water'].includes(r.unit), 'W7: a word met for the first time in recall is the typed cloze: ' + r.unit + ' ' + r.form);
    assert(await st.locator('#study-stage [data-wd-gloss]').isVisible(), 'W7: its cue the translation a person wrote');
    await st.close();
    // a word already met: the recall card
    await fresh('en-it');
    r = await drawn('en-it', 'run', x => x.form === 9, SCHED.mature);
    for (const [ctx, label, typed, found] of [[desk, 'desk', 'Yesterday she ran home.', 'yes'], [desk, 'desk2', 'She jogs to school.', 'no'],
                                               [phone, 'phone', '', 'none']]) {
      const p = await study(ctx, 'en-it', 'recall card ' + label);
      r = await cur(p);
      eq([r.form, r.direction, r.label], [9, 'production', 'Recall the sentence'], `W7 ${label}: the recall card`);
      const tr = await p.locator('#study-stage [data-wd-gloss]').textContent();
      assert(['Lei corre a scuola ogni mattina.', 'Corro nel parco la domenica.'].includes(tr.trim()), `W7 ${label}: the Italian sentence shown: ${tr}`);
      // (the renderer keeps a translate-sentence's accepted answers in an attribute, as for the door's own form 4: read
      // by nothing shown)
      const shown = await p.locator('#study-stage').innerText();
      assert(!shown.includes(r.answer), `W7 ${label}: the English sentence nowhere on the page before the answer`);
      eq(await p.locator('#btn-check').textContent(), 'Show the answer', `W7 ${label}: "Show the answer", typing optional`);
      eq(await p.locator('#study-stage .ex-translate-check').count(), 0, `W7 ${label}: no Compare that would judge the sentence`);
      if (typed) await p.locator('#study-stage textarea, #study-stage input[type=text]').first().fill(typed);
      if (label === 'phone') await shot(p, 'w7-recall-phone-before');
      await p.locator('#btn-check').click();
      await until(() => p.locator('[data-wd-found]:not([data-wd-found=""])').getAttribute('data-wd-found').then(v => v && v !== ''), 5000, 'the word found or not');
      eq(await p.locator('[data-wd-found]').getAttribute('data-wd-found'), found, `W7 ${label}: the word ${found === 'yes' ? 'found, in an inflected form' : found === 'no' ? 'not found, said' : 'not looked for: nothing typed'}`);
      const fl = await p.locator('[data-wd-found]').textContent();
      assert(found === 'yes' ? fl === 'The word is in what you wrote: “ran”.' : found === 'no' ? fl === '“run” is not in what you wrote, in any of its forms.' :
             fl === 'Nothing typed: compare the sentence you thought of.', `W7 ${label}: ${fl}`);
      eq(await p.locator('#study-stage [data-wd-sentence] .wd-asked').first().textContent(), r.sentence_view.text.substr(r.sentence_view.marks[0][0], r.sentence_view.marks[0][1]),
         `W7 ${label}: the sentence shown with the card's word marked`);
      if (typed) eq(await p.locator('#study-stage textarea, #study-stage input[type=text]').first().inputValue(), typed, `W7 ${label}: what was typed beside it`);
      assert(await p.locator('#rating-bar').isVisible(), `W7 ${label}: the person grades it with the door's grades`);
      assert(!/Right\./.test(await p.locator('#study-result').textContent()), `W7 ${label}: the machine never marks the sentence right`);
      await shot(p, `w7-recall-${label}-after`);
      if (label === 'desk') {
        await p.locator('[data-rating="good"]').click();
        await until(async () => (JSON.parse(await Deno.readTextFile(schedPath('en-it', 'run'))).history || []).some(h => h.form === 9), 5000, 'the grade written');
        const s = JSON.parse(await Deno.readTextFile(schedPath('en-it', 'run')));
        const last = s.history[s.history.length - 1];
        eq([last.form, last.rating], [9, 'good'], 'W7: the word scheduled by the person\'s grade');
        await drawn('en-it', 'run', x => x.form === 9, SCHED.mature);
      }
      await p.close();
    }
    // English glossed in Persian: the prompt right to left
    await api('/words/api/settings', {code: 'en', gloss: 'fa', changes: {practice: 'recall'}});
    await fresh('en-fa');
    await drawn('en-fa', 'dog', x => x.form === 9, SCHED.mature);
    const pf = await study(phone, 'en-fa', 'recall en-fa');
    eq(await pf.locator('#study-stage [data-wd-gloss]').evaluate(e => [e.getAttribute('lang'), e.getAttribute('dir')]), ['fa', 'rtl'],
       'W7: a Persian prompt is set right to left');
    await shot(pf, 'w7-recall-en-fa-phone-before');
    await pf.close();
    await api('/words/api/settings', {code: 'en', gloss: 'fa', changes: {practice: null}});
    // switching back loses nothing
    const before = await Deno.readTextFile(schedPath('en-it', 'run'));
    await api('/words/api/settings', {code: 'en', gloss: 'it', changes: {practice: 'door'}});
    eq(await Deno.readTextFile(schedPath('en-it', 'run')), before, 'W7: switching back to the door\'s way leaves the schedule as it was');
    await api('/words/api/settings', {code: 'en', gloss: 'it', changes: {practice: null}});
  }

  eq(errors, [], 'no page error, no failed request');
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
  try { await Deno.remove(TMP, {recursive: true}); } catch (_) {}
}
if (failure) {
  console.log(log.join('').split('\n').slice(-30).join('\n'));
  console.error(failure.message);
  Deno.exit(1);
}
console.log(`words_sentence: ${passed} passed`);
