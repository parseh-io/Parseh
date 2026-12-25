// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_pictures.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// A WORD'S PICTURE IS A PICTURE OF THE MEANING ITS CARD TEACHES (a0.8.5, the pictures-by-meaning brief; the owner's
// card: پیش, دور, پر and بخش with a ring, two discs and a shop's departments), DRIVEN on the real hub over
// tests/words_pictures_harness.py's tree: a Persian-English pack built by lib/wordpack.py from his dictionary's entries
// of the four words and his ARASAAC lists' pictograms of them.  On a computer at 1280x800 with a mouse, at a phone's
// width (390x844, a finger) and in the app mode (PARSEH_APP, the launch key) at a phone's width, each picture type is
// drawn for each word and opened on the study page, and the pictures are READ FROM WHAT THE PAGE DRAWS (their numbers):
//
//  a) picture_word, picture_choice, picture_name for دور ("far"): only 30385 or 36759 (far, distant), never the ring
//     (20099) nor "around" (5376) -- in a choice of four, the right one of them and no wrong one of the word's
//  b) the same for پر, two units: پر|full shows a "full" picture only, پر|feather a feather only
//  c) پیش ("ago", an adverb's meaning) and بخش ("part": no keyword of its pictures says it) are never asked by picture
//  d) match_pictures: each word's picture is one of its own meaning's, no two of one meaning, none of the owner's
//     wrong four
//  f) THE WORD'S PAGE DRAWS EACH MEANING'S PICTURES (a0.8.5, the Your words lane): under "In the dictionary", پر's
//     "full" pictures under the line of full, its feathers under feather and nowhere else; small; the ARASAAC credit
//     once; a word with none (بخش) draws none and no credit; light and dark
//  e) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until, SCHED, fileOf, root, PY } from './lib/words_f_common.mjs';

const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
const ALL = ['meaning', 'bank', 'typed', 'build', 'whole', 'word', 'word_meaning', 'picture_word', 'picture_choice',
             'picture_name', 'match', 'match_pictures'];
const FAR = [30385, 36759], FULL = [4688, 5455, 26176, 31190], FEATHER = [5545, 7208];
const WRONG = [20099, 5376, 5367, 9839, 16129, 27093];     // the ring, around, next to, past, department, piece
const KEY = 'pictures-by-meaning-app-key-of-the-tests-0123';
const WANT = {'دور': FAR, 'پر|full': FULL, 'پر|feather': FEATHER, 'پر': FULL, 'خانه': [100], 'کتاب': [101]};
const FORM = {picture_word: 7, picture_choice: 8, picture_name: 8};
let browser;

async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}
const nums = md => [...(md || '').matchAll(/arasaac-(\d+)\.png/g)].map(m => +m[1]);
const later = '2027-06-01T09:00:00+00:00';

async function run(env, kind, app) {
  const {B, TMP} = env;
  const touch = kind === 'phone';
  const ctx = await ctxOf(browser, B, kind);
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: B}]);
  const where = app ? 'the app at 390px' : touch ? 'a phone at 390px' : 'a computer at 1280px';
  const units = JSON.parse(await Deno.readTextFile(`${TMP}/units.json`));
  const dir = `${TMP}/words/fa-en/schedule`;

  // only the types asked; every unit met and due later, the one asked due now with `k` answers
  async function only(types) {
    const r = await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {types_off: ALL.filter(t => !types.includes(t)),
                                                                                         new_per_day: 0}});
    if (r.status !== 200) throw Error('the settings were refused: ' + JSON.stringify(r.json));
  }
  async function due(unit, k, met = null) {
    try { await Deno.remove(dir, {recursive: true}); } catch (_) {}
    await Deno.mkdir(dir, {recursive: true});
    for (const u of met || units) {
      const s = SCHED.mature(u.split('|')[0], u === unit ? k : 3);
      if (u.includes('|')) s.trans = u.split('|')[1];
      if (u !== unit) s.state.due = later;
      await Deno.writeTextFile(`${dir}/${fileOf(u)}`, JSON.stringify(s));
    }
  }
  async function draw(unit, test, tries = 40, met = null) {
    for (let k = 0; k < tries; k++) {
      await due(unit, k, met);
      const got = (await env.api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}})).json;
      const ex = got && (got.exercise || got);
      if (got && got.unit === unit && ex && test(ex)) return ex;
    }
    return null;
  }
  // the page's own drawing of the exercise the server gives: the numbers of its pictures, read from the DOM
  async function drawn(label) {
    const page = await ctx.newPage();
    env.watch(page, label);
    await page.goto(`${B}/words/fa-en/study`);
    await until(() => cur(page), 10000, 'the exercise of ' + label);
    await until(async () => (await page.locator('#study-stage img').count()) > 0, 8000, 'the pictures of ' + label);
    const srcs = await page.locator('#study-stage img').evaluateAll(xs => xs.map(x => x.getAttribute('src') || ''));
    const shownAll = await page.locator('#study-stage img').evaluateAll(xs => xs.every(x => x.complete && x.naturalWidth > 0));
    await shot(page, label.replace(/[^\w-]+/g, '-'));
    const r = await cur(page);
    await page.close();
    return {pics: srcs.map(s => +((s.match(/(\d+)\.png(?:[?#].*)?$/) || [])[1] || 0)), shownAll, form: r && r.form};
  }

  for (const [ty, form] of Object.entries(FORM)) {
    await only([ty]);
    // (a choice among four needs a word that names one pictogram, as before: the house and the book; the owner's
    // words name four to six, and are asked by "the word for a picture" and in a match)
    for (const unit of ty === 'picture_word' ? ['دور', 'پر|full', 'پر|feather'] : ['خانه', 'کتاب']) {
      await part(`a, b) ${where}: ${ty} of ${unit}`, async () => {
        const ex = await draw(unit, ex => ex.form === form && nums(ex.markdown).length > 0);
        check(!!ex, `${unit}: the server draws ${ty}`);
        if (!ex) return;
        const page = await drawn(`${kind}${app ? '-app' : ''}-${ty}-${unit}`);
        check(page.form === form, `${unit}: the page shows it (form ${page.form})`);
        check(page.shownAll, `${unit}: every picture drawn`);
        const want = WANT[unit];
        const answer = ex.answer && /^\d+$/.test(String(ex.answer)) ? +ex.answer : null;
        if (answer !== null) {
          // a choice among four pictures: the right one of the meaning, no wrong one of the word's other meanings
          check(want.includes(answer) && page.pics.includes(answer), `${unit}: the right picture ${answer} is of its meaning`);
          // the wrong ones: each another word's picture of its own meaning (far, full, a house, a book), never the
          // ring, the discs, the department, the piece nor the feather
          const others = page.pics.filter(p => p !== answer);
          check(others.length >= 1 && others.every(p => [...FAR, ...FULL, 100, 101].includes(p) && !want.includes(p)),
                `${unit}: each wrong option another word's picture of its meaning: ${others.join(', ')}`);
        } else {
          check(page.pics.length > 0 && page.pics.every(p => want.includes(p)), `${unit}: the picture is of its meaning: ${page.pics.join(', ')}`);
        }
        check(JSON.stringify(page.pics.slice().sort()) === JSON.stringify(nums(ex.markdown).slice().sort()),
              `${unit}: the page draws the server's pictures`);
      });
    }
    for (const unit of ['پیش', 'بخش']) {
      await part(`c) ${where}: ${ty} never asks ${unit}`, async () => {
        const ex = await draw(unit, ex => nums(ex.markdown).length > 0, 12);
        check(ex === null, `${unit}: no exercise of ${unit} shows a picture`);
      });
    }
  }

  await part(`d) ${where}: match_pictures`, async () => {
    // a match is never the one type ticked (the door asks a word's first exercise of another): the word for a picture beside it
    await only(['match_pictures', 'picture_word']);
    // (the words met: the four with a picture of their meaning; پیش and بخش, with none, would make it a match of meanings)
    const ex = await draw('دور', ex => ex.form === 10 && /arasaac-/.test(ex.markdown || ''), 120, ['دور', 'پر|full', 'خانه', 'کتاب']);
    check(!!ex, 'the server draws a match with pictures');
    if (!ex) return;
    const page = await drawn(`${kind}${app ? '-app' : ''}-match`);
    check(page.form === 10 && page.pics.length >= 3, `the page shows the match with ${page.pics.length} pictures: ${page.pics.join(', ')}`);
    check(new Set(page.pics).size === page.pics.length, 'no picture twice');
    check(!page.pics.some(p => WRONG.includes(p) || FEATHER.includes(p)), 'none of the owner\'s wrong four, nor the feather');
    const rows = [...ex.markdown.matchAll(/^- (.*?) => !\[picture \d+\]\(images\/arasaac-(\d+)\.png\)/gm)].map(m => [m[1].replace(/\[|\]|\{[^}]*\}/g, '').trim(), +m[2]]);
    check(rows.every(([h, p]) => (WANT[h] || []).includes(p)), 'each word with a picture of its own meaning: ' + rows.map(r => r.join(' ')).join(' · '));
    check(rows.filter(([h]) => h === 'دور' || h === 'پر').length >= 1, 'the card word among them');
  });
  await part(`f) ${where}: the word's page draws each meaning's pictures`, async () => {
    for (const dark of [false, true]) {
      const c2 = await ctxOf(browser, B, kind, dark);
      if (app) {
        // the app keeps its own palette, the server's setting (lib/prefs.py; lib/devkit.js reads it from the cookie the
        // server sends), not the browser's colour scheme: chosen as the gear would
        await c2.addCookies([{name: 'parseh_app_key', value: KEY, url: B}]);
        await env.api('/__prefs', {settings: {parseh_theme: {v: dark ? 'dark' : 'light', at: Date.now() / 1000}}});
      }
      const page = await c2.newPage();
      env.watch(page, 'word page ' + kind);
      await page.goto(`${B}/words/fa-en/word/${fileOf('پر').slice(0, -5)}`);
      await page.waitForSelector('[data-wd-dicts]');
      const by = await page.locator('[data-wd-dl-pics]').evaluateAll(xs => xs.map(x =>
        [x.getAttribute('data-wd-dl-pics'), [...x.querySelectorAll('img')].map(i => +i.dataset.pid),
         (x.closest('li') ? x.closest('li').querySelector('.wd-dl-t').textContent : '')]));
      const of = m => (by.find(b => b[0] === m) || [null, []])[1];
      check(of('full').length > 0 && of('full').every(p => FULL.includes(p)), `پر (${dark ? 'dark' : 'light'}): "full" its own pictures: ${of('full')}`);
      check(of('feather').length > 0 && of('feather').every(p => FEATHER.includes(p)), `پر: the feathers under "feather": ${of('feather')}`);
      check(by.every(b => b[0] === 'full' ? !b[1].some(p => FEATHER.includes(p)) : true), 'no feather beside "full"');
      const size = await page.locator('.wd-dl-pic').first().evaluate(i => [i.getBoundingClientRect().width, i.complete && i.naturalWidth > 0]);
      check(size[0] <= 50 && size[1], `small (${size[0]} px) and drawn`);
      check(await page.evaluate(() => { const m = getComputedStyle(document.body).backgroundColor.match(/\d+/g).map(Number);
        return (m[0] + m[1] + m[2]) / 3 < 100; }) === dark, dark ? 'drawn in the dark theme' : 'drawn in a light one');
      check(await page.locator('[data-wd-dicts-pics-credit]').count() === 1 &&
            /Sergio Palao.*ARASAAC/.test(await page.locator('[data-wd-dicts-pics-credit]').textContent()), 'the ARASAAC credit, once');
      check(await page.evaluate(() => document.scrollingElement.scrollWidth <= document.documentElement.clientWidth), 'nothing sideways');
      await shot(page, `${kind}${app ? '-app' : ''}-${dark ? 'dark' : 'light'}-word-page`);
      await page.goto(`${B}/words/fa-en/word/${fileOf('بخش').slice(0, -5)}`);
      await page.waitForSelector('[data-wd-dicts]');
      check(await page.locator('[data-wd-dl-pics], [data-wd-dicts-pics-credit]').count() === 0, 'بخش, with no picture of its meaning: none, and no credit');
      await c2.close();
    }
  });
  await ctx.close();
}

async function appHubUp() {
  const TMP = await Deno.makeTempDir({prefix: 'parseh-wpics-app-'});
  const td = new TextDecoder();
  const b = await new Deno.Command(PY, {args: ['tests/words_pictures_harness.py', 'build', TMP], cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  if (!b.success) throw Error('the tree could not be built:\n' + td.decode(b.stderr));
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}), PORT = l.addr.port;
  l.close();
  const hub = new Deno.Command(PY, {args: ['tests/words_pictures_harness.py', 'serve', TMP, String(PORT)], cwd: root,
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
  desk = await hubUp('parseh-wpics-', 'tests/words_pictures_harness.py');
  await run(desk, 'desk', false);
  await run(desk, 'phone', false);
  app = await appHubUp();
  await run(app, 'phone', true);
  await part('e) nothing went wrong', async () => {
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
