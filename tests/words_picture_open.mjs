// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_picture_open.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// AFTER THE ANSWER, THE WORD OF A PICTURE CARD OPENS IN THE DICTIONARY (a0.8.4, the owner's words of 2026-12-12: "a
// pictogram-only word should allow the user once it has answered to see the word from the dictionary"), DRIVEN on
// the real hub over tests/words_picture_harness.py's tree: a Persian pack glossed in English (داخل "inside", the
// owner's example, and seven more words of place, each with a pictogram; the dictionary knows داخل and two sentences
// hold it) and tests/words_f_fixture.py's Spanish one.  For each pair, at 1280x800 with a mouse and in the app mode
// at 390x844 with a finger:
//
//  a) picture_choice ("Which picture is داخل?"): before the answer the word is a control that does not open -- a tap
//     says "This is the word the exercise asks: it opens after the answer." -- and nothing else is; after it, the
//     word opens a cloud with the pack's own entry (its meaning in the gloss language), read raw from the page, and
//     under it, for داخل, what the help after the answer adds: the dictionary's entry and the sentences somebody
//     translated that hold it
//  b) picture_name: the four words of the options plain before the answer; after a wrong answer each opens its own
//     entry, the right one and the others, by its key; a tap on an option opens its word and never changes the answer;
//     Enter and Space open a focused word, Escape closes it
//  c) picture_word, typed: nothing opens before; after a miss the typed field and the verdict's answer open the
//     word's entry; and on a flip card ("Show the answer") its back
//  d) match_pictures: nothing opens before; once the match is answered each of its words opens its own entry
//  e) the app mode at a phone's width: each cloud is placed on the screen, and Android's back (ParsehPage.onBack)
//     closes it
//  f) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until, SCHED, fileOf } from './lib/words_f_common.mjs';

const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
const ALL = ['meaning', 'bank', 'typed', 'build', 'whole', 'word', 'word_meaning', 'picture_word', 'picture_choice',
             'picture_name', 'match', 'match_pictures'];
// the pairs, the word asked (the lowest rank, with a pictogram) and its meaning, and the words of a match
const PAIRS = [
  {code: 'fa', gloss: 'en', word: 'داخل', meaning: 'inside', wrong: 'غلط', dict: true,
   met: ['داخل', 'بیرون', 'بالا', 'پایین', 'کنار', 'جلو', 'پشت', 'میان']},
  {code: 'es', gloss: 'en', word: 'mama', meaning: 'meaning 1', wrong: 'zzz', dict: false,
   met: ['mama', 'mape', 'malo', 'masi', 'maru', 'mata', 'mano', 'mave']}];
const KEY = 'picture-open-app-key-of-the-tests-0123456789';
let browser;

async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}

async function run(env, kind, app) {
  const {B, TMP} = env;
  const touch = kind === 'phone';
  const ctx = await ctxOf(browser, B, kind);
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: B}]);
  const press = (loc) => touch ? loc.tap() : loc.click();
  const where = app ? 'the app at 390px' : 'a computer at 1280px';

  // only the type asked, the rest unticked; the schedules emptied and the word asked the only new one: a0.8.5 draws
  // the next new word at random, a commoner likelier (it drew میان before داخل), so the others are met, due later
  async function only(P, type, extra = {}) {
    const r = await env.api('/words/api/settings', {code: P.code, gloss: P.gloss, changes: {types_off: ALL.filter(t => ![].concat(type).includes(t)),
                                                                                             direction: 'production', ...extra}});
    if (r.status !== 200) throw Error('the settings were refused: ' + JSON.stringify(r.json));
    const dir = `${TMP}/words/${P.code}-${P.gloss}/schedule`;
    try { await Deno.remove(dir, {recursive: true}); } catch (_) {}
    await Deno.mkdir(dir, {recursive: true});
    for (const k of P.met.filter(x => x !== P.word)) {
      const s = SCHED.mature(k, 2);
      s.state.due = '2027-06-01T09:00:00+00:00';
      await Deno.writeTextFile(`${dir}/${fileOf(k)}`, JSON.stringify(s));
    }
    return dir;
  }
  async function study(P, label) {
    const page = await ctx.newPage();
    env.watch(page, label);
    await page.goto(`${B}/words/${P.code}-${P.gloss}/study`);
    await until(() => cur(page), 10000, 'the first exercise of ' + label);
    if (app) check(await page.evaluate(() => document.documentElement.hasAttribute('data-app')), `${label}: the app mode, the page knows it`);
    return page;
  }
  const clouds = page => page.locator('[data-wd-cloud]');
  // the cloud of a control, read raw: its first entry's head and meanings, and the whole text
  async function opened(page, x, label) {
    await press(x);
    const c = clouds(page);
    await until(async () => (await c.count()) === 1 && (await c.locator('[data-wd-entry], [data-wd-cloud-closed], [data-wd-cloud-none]').count()) > 0,
                8000, 'the cloud of ' + label);
    const e = c.locator('[data-wd-entry]').first();
    const out = {text: (await c.innerText()).replace(/\s+/g, ' ').trim(), head: '', means: []};
    if (await e.count()) {
      out.head = (await e.locator('.wd-cloud-word').innerText()).trim();
      out.means = await e.locator('.wd-cloud-means li').allInnerTexts();
    }
    console.log(`    [${label}] the cloud says: ${out.text}`);
    if (touch) {
      const b = await c.boundingBox(), w = await page.evaluate(() => innerWidth);
      check(b && b.x >= 0 && b.x + b.width <= w + 0.5, `${label}: the cloud placed on the screen (${b && Math.round(b.x)}..${b && Math.round(b.x + b.width)} of ${w})`);
    }
    return out;
  }
  async function closeIt(page, label) {
    if (app) {
      await page.evaluate(() => window.ParsehPage.onBack());
      check(await clouds(page).count() === 0, `${label}: Android's back closes the cloud`);
    } else {
      await page.keyboard.press('Escape');
      check(await clouds(page).count() === 0, `${label}: Escape closes the cloud`);
    }
  }
  const verdictText = page => page.locator('#study-result').innerText().catch(() => '');
  async function checked(page) {
    await press(page.locator('#btn-check'));
    await until(async () => /Right|Not quite|One letter/.test(await verdictText(page)), 8000, 'the verdict');
  }
  // the controls of a picture card, after the answer
  const openControls = page => page.locator('[data-wd-pic][data-wd-asked-open]');
  async function looksOpen(page, label) {
    const xs = await openControls(page).evaluateAll(xs => xs.map(x => ({cls: x.classList.contains('wd-w-open'), role: x.getAttribute('role'),
      tab: x.getAttribute('tabindex')})));
    check(xs.length > 0 && xs.every(x => x.cls && x.role === 'button' && x.tab === '0'),
          `${label}: each word looks openable as a sentence's opened word does (wd-w-open, a button role, in the tab order): ${JSON.stringify(xs)}`);
  }

  for (const P of PAIRS) {
    const pair = `${P.code}-${P.gloss}`;
    const tag = `${pair}, ${where}`;

    await part(`a) ${tag}: picture_choice`, async () => {
      await only(P, 'picture_choice');
      const page = await study(P, 'picture_choice ' + tag);
      const r = await cur(page);
      check(r.form === 8 && r.word.head === P.word && !!page.locator('#study-stage .ex-option img'), `${tag}: "Which picture is ${P.word}?"`);
      const asked = page.locator('#study-stage .ex-prompt [data-wd-asked]');
      check(await asked.count() === 1 && !(await asked.getAttribute('data-wd-asked-open') !== null), `${tag}: before the answer the word is a control that does not open`);
      check(await page.locator('#study-stage [data-wd-pic][data-wd-asked-open]').count() === 0, `${tag}: and nothing on the card opens`);
      const closed = await opened(page, asked, `${tag} before`);
      check(closed.text === 'This is the word the exercise asks: it opens after the answer.', `${tag}: a tap says it opens after the answer`);
      await closeIt(page, `${tag} before`);
      await shot(page, `${P.code}-picture-choice-${kind}-before`);
      await press(page.locator('#study-stage .ex-option[data-correct="0"]').first());
      await checked(page);
      await looksOpen(page, tag);
      const got = await opened(page, page.locator('#study-stage .ex-prompt [data-wd-asked-open]'), `${tag} after`);
      check(got.head === P.word && got.means.includes(P.meaning), `${tag}: after the answer the word opens the pack's entry: ${got.head} — ${got.means.join('; ')}`);
      check(/From the practice pack/.test(got.text), `${tag}: said to be the pack's`);
      if (P.dict) {
        const more = clouds(page).locator('[data-wd-more]');
        await until(() => more.count(), 8000, 'the help after the answer');
        const dd = await more.locator('[data-wd-dict-entry]').count(), pairs = await more.locator('[data-wd-pair]').allInnerTexts();
        console.log(`    [${tag}] under it: ${(await more.innerText()).replace(/\s+/g, ' ')}`);
        check(dd >= 1 && /inside, within/.test(await more.innerText()), `${tag}: under it the dictionary's entry (The dictionary — not a gloss)`);
        check(pairs.length === 2 && pairs.every(t => t.includes(P.word)), `${tag}: and the sentences somebody translated that hold it: ${pairs.length}`);
        check(await clouds(page).evaluate(c => {
          const e = c.querySelector('[data-wd-entry]:not([data-wd-dict-entry])'), m = c.querySelector('[data-wd-more]');
          return !!(e && m && (e.compareDocumentPosition(m) & Node.DOCUMENT_POSITION_FOLLOWING) && !m.contains(e));
        }), `${tag}: the pack's entry first, the dictionary's under it`);
      }
      await shot(page, `${P.code}-picture-choice-${kind}-after`);
      await closeIt(page, `${tag} after`);
      await page.close();
    });

    await part(`b) ${tag}: picture_name`, async () => {
      await only(P, 'picture_name');
      const page = await study(P, 'picture_name ' + tag);
      const r = await cur(page);
      check(r.form === 8 && (r.after.words || []).length === 4, `${tag}: "Which word names this picture?", four words (${(r.after.words || []).map(w => w.text).join(', ')})`);
      check(await page.locator('#study-stage [data-wd-pic]').count() === 0, `${tag}: before the answer its words are plain: they are its options`);
      const wrong = page.locator('#study-stage .ex-option[data-correct="0"]').first();
      const wrongWord = (await wrong.innerText()).trim();
      await press(wrong);
      await checked(page);
      check(/Not quite/.test(await verdictText(page)), `${tag}: a wrong option chosen, "Not quite"`);
      await looksOpen(page, tag);
      check(await openControls(page).count() === 4, `${tag}: after the answer the four words open`);
      const selected = () => page.locator('#study-stage .ex-option.selected').allInnerTexts();
      const before = await selected();
      const right = await opened(page, page.locator('#study-stage .ex-option[data-correct="1"] [data-wd-pic]'), `${tag} right option`);
      check(right.head === P.word && right.means.includes(P.meaning), `${tag}: the right one opens its entry: ${right.head} — ${right.means.join('; ')}`);
      await closeIt(page, `${tag} right option`);
      const other = await opened(page, page.locator('#study-stage .ex-option[data-correct="0"] [data-wd-pic]').first(), `${tag} another option`);
      const want = (r.after.words || []).find(w => w.text === wrongWord);
      check(other.head === wrongWord && other.means.length > 0 && !other.means.includes(P.meaning),
            `${tag}: another option opens its own entry, by its key (${want && want.key}): ${other.head} — ${other.means.join('; ')}`);
      await shot(page, `${P.code}-picture-name-${kind}-after`);
      await closeIt(page, `${tag} another option`);
      // a press on an option, beside its word, changes nothing
      const box = await page.locator('#study-stage .ex-option[data-correct="1"]').boundingBox();
      if (touch) await page.touchscreen.tap(box.x + 3, box.y + 3); else await page.mouse.click(box.x + 3, box.y + 3);
      check(JSON.stringify(await selected()) === JSON.stringify(before), `${tag}: a press on an option does not change the answer`);
      if (!touch) {
        // ENTER AND SPACE on a focused word; Escape closes
        const w = page.locator('#study-stage [data-wd-pic]').nth(1);
        await w.focus();
        await page.keyboard.press('Enter');
        await until(() => clouds(page).locator('[data-wd-entry]').count(), 6000, 'Enter');
        check(true, `${tag}: Enter opens a focused word`);
        await page.keyboard.press('Escape');
        check(await clouds(page).count() === 0, `${tag}: Escape closes it`);
        await w.focus();
        await page.keyboard.press(' ');
        await until(() => clouds(page).locator('[data-wd-entry]').count(), 6000, 'Space');
        check(true, `${tag}: and Space`);
        const ring = await w.evaluate(x => getComputedStyle(x).outlineStyle);
        check(ring === 'solid', `${tag}: with a focus ring (${ring})`);
        await page.keyboard.press('Escape');
      }
      await page.close();
    });

    await part(`c) ${tag}: picture_word`, async () => {
      await only(P, 'picture_word', {cards: 'typed'});
      const page = await study(P, 'picture_word ' + tag);
      const r = await cur(page);
      check(r.form === 7 && r.graded === 'auto', `${tag}: "Type the word for this picture"`);
      check(await page.locator('#study-stage [data-wd-pic]').count() === 0, `${tag}: before the answer nothing opens`);
      const i = page.locator('#study-stage input.ex-typed-input');
      await i.fill(P.wrong);
      await checked(page);
      check(/Not quite/.test(await verdictText(page)), `${tag}: a miss`);
      await looksOpen(page, tag);
      const a = await opened(page, page.locator('#study-result [data-wd-answer][data-wd-pic]'), `${tag} the answer`);
      check(a.head === P.word && a.means.includes(P.meaning), `${tag}: the verdict's answer opens the word's entry: ${a.head} — ${a.means.join('; ')}`);
      await closeIt(page, `${tag} the answer`);
      const f = await opened(page, page.locator('#study-stage .ex-typed[data-wd-pic]'), `${tag} the field`);
      check(f.head === P.word, `${tag}: so does the field: ${f.head}`);
      await shot(page, `${P.code}-picture-word-${kind}-after`);
      await closeIt(page, `${tag} the field`);
      await page.close();
      // the flip card
      await only(P, 'picture_word', {cards: 'flip'});
      const flip = await study(P, 'picture_word flip ' + tag);
      const rf = await cur(flip);
      check(rf.form === 7 && rf.graded === 'self', `${tag}: the flip card of the picture`);
      check(await flip.locator('#study-stage [data-wd-pic]').count() === 0, `${tag}: before "Show the answer" nothing opens`);
      await press(flip.locator('#btn-show'));
      const back = flip.locator('#study-stage .ex-card-back [data-wd-pic]');
      await until(() => back.isVisible(), 5000, 'the back');
      const b = await opened(flip, back, `${tag} the flip card's back`);
      check(b.head === P.word && b.means.includes(P.meaning), `${tag}: the back's word opens its entry: ${b.head} — ${b.means.join('; ')}`);
      check(await flip.locator('#study-stage .ex-card-back').isVisible(), `${tag}: and the card stays turned`);
      await shot(flip, `${P.code}-picture-word-flip-${kind}-after`);
      await closeIt(flip, `${tag} the flip card`);
      await flip.close();
      await env.api('/words/api/settings', {code: P.code, gloss: P.gloss, changes: {cards: 'typed'}});
    });

    await part(`d) ${tag}: match_pictures`, async () => {
      // a match is never the one type ticked (the door asks a word's first exercise of another): the word for a picture beside it
      const dir = await only(P, ['match_pictures', 'picture_word']);
      const later = '2027-06-01T09:00:00+00:00';
      for (const k of P.met.slice(1)) {
        const s = SCHED.mature(k, 2);
        s.state.due = later;
        await Deno.writeTextFile(`${dir}/${fileOf(k)}`, JSON.stringify(s));
      }
      let r = null;
      for (let k = 0; k < 120 && !r; k++) {
        await Deno.writeTextFile(`${dir}/${fileOf(P.met[0])}`, JSON.stringify(SCHED.mature(P.met[0], k)));
        const got = (await env.api('/words/api/next', {code: P.code, gloss: P.gloss, filter: {}})).json;
        if (got && got.form === 10 && got.match && got.match.pictures) r = got;
      }
      check(!!r, `${tag}: the server draws a match with pictures`);
      if (!r) return;
      const page = await study(P, 'match ' + tag);
      const rr = await cur(page);
      check(rr.form === 10 && rr.match.pictures, `${tag}: the match of pictures: ${rr.match.rows.map(x => x.head).join(', ')}`);
      check(await page.locator('#study-stage [data-wd-pic]').count() === 0, `${tag}: before the answer nothing opens`);
      const rows = rr.match.rows;
      for (let i = 0; i < rows.length; i++) {
        const drop = page.locator(`#study-stage .ex-match-drop[data-answer="p${i}"]`);
        await press(drop);
        await press(page.locator(`#study-stage .ex-cloud .ex-cloud-pick[data-pick="p${i}"]`));
        await until(() => drop.locator('.ex-item').count(), 4000, 'the word in place ' + i);
      }
      await checked(page);
      await looksOpen(page, tag);
      check(await openControls(page).count() === rows.length, `${tag}: once answered each of its ${rows.length} words opens`);
      for (let i = 0; i < rows.length; i++) {
        const got = await opened(page, page.locator(`#study-stage .ex-item[data-item="p${i}"] [data-wd-pic]`), `${tag} row ${i}`);
        check(got.head === rows[i].head && got.means.includes(rows[i].meaning), `${tag}: ${rows[i].head} opens its own entry: ${got.head} — ${got.means.join('; ')}`);
        if (i === 0) await shot(page, `${P.code}-match-pictures-${kind}-after`);
        await closeIt(page, `${tag} row ${i}`);
      }
      await page.close();
    });
  }
  await ctx.close();
}

/* THE HUB IN THE APP MODE (PARSEH_APP): every door answers only with the launch key (the cookie the app's shell
   sets), so the hub is waited for, and asked, with it -- tests/lib/words_f_common.mjs hubUp's way otherwise. */
async function appHubUp() {
  const {root, PY} = await import('./lib/words_f_common.mjs');
  const TMP = await Deno.makeTempDir({prefix: 'parseh-wpic-app-'});
  const td = new TextDecoder();
  const b = await new Deno.Command(PY, {args: ['tests/words_picture_harness.py', 'build', TMP], cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  if (!b.success) throw Error('the tree could not be built:\n' + td.decode(b.stderr));
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}), PORT = l.addr.port;
  l.close();
  const hub = new Deno.Command(PY, {args: ['tests/words_picture_harness.py', 'serve', TMP, String(PORT)], cwd: root,
    env: {PARSEH_APP: 'android', PARSEH_APP_KEY: KEY}, stdout: 'null', stderr: 'null'}).spawn();
  const B = `http://127.0.0.1:${PORT}`, cookie = {Cookie: 'parseh_app_key=' + KEY};
  for (const t = Date.now();;) {
    try { const r = await fetch(B + '/__activity', {headers: cookie}); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() - t > 90000) throw Error('the hub in the app mode did not start');
    await new Promise(r => setTimeout(r, 250));
  }
  const errors = [];
  return {TMP, B, errors,
    watch(page, label) {
      page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
      page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
    },
    async api(path, body) {
      const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json', ...cookie}, body: JSON.stringify(body)}
                                           : {headers: cookie});
      return {status: r.status, json: await r.json().catch(() => null)};
    },
    async close() {
      try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
      try { await Deno.remove(TMP, {recursive: true}); } catch (_) {}
    }};
}

let desk = null, app = null;
try {
  browser = await browserUp();
  desk = await hubUp('parseh-wpic-', 'tests/words_picture_harness.py');
  await run(desk, 'desk', false);
  // THE APP MODE: the same page, served by an install that is the app (PARSEH_APP), at a phone's width
  app = await appHubUp();
  await run(app, 'phone', true);
  await part('f) nothing went wrong', async () => {
    const errs = desk.errors.concat(app.errors);
    check(errs.length === 0, 'no page error: ' + errs.join(' | '));
    check(await desk.configSame(), "the checkout's config/ as it was");
  });
} finally {
  if (browser) await browser.close().catch(() => {});
  if (desk) await desk.close();
  if (app) await app.close();
}
console.log(`${counter.passed} passed, ${failed.length} failed`);
if (failed.length) {
  failed.forEach(f => console.log('  FAILED: ' + f));
  Deno.exit(1);
}
