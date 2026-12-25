// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_fixes_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE STUDY PAGE'S SIDE OF THE WORDS EVALUATION'S FIXES (a0.8.3, TODOs/words-evaluation/report/fixes.md), DRIVEN on
// the real hub over tests/words_fixes_page_harness.py's tree (tests/words_f_fixture.py's Spanish pack, its pictograms,
// and `tilo`, whose one sentence is an example of its Wiktionary entry).  Each part fails on the a0.8.2 page:
//
//  a) 11 credits (c): the lowest value of "The sentences the door may use" says what it holds -- every sentence a
//     person translated directly, not "Tatoeba's direct translations only"
//  b) 4 picture-meaning: "Choose the meaning" shows no pictogram before the answer; it comes with the feedback, and
//     its credit with the line under the exercise
//  c) 18 source-note: the line under a Wiktionary example names the collection, not the entry (the missing word),
//     until the answer; then the full line
//  d) 14 self-rate: after a miss on "Type the missing word" the page says when "I was right" applies (a gap may take
//     another word), and "I was right" counts it
//  e) 13 fold: a typed answer right but for an accent is "Right — mind the spelling", the answer shown as written
//  f) 14 self-rate: after a miss on "Build the sentence", the same for another order
//  h) the marker's bound (after the second measurement): a "Type the word" card that accepts 126 answers (every form
//     of `hablar`, fixes.md 12 (A)) is marked -- the judge door took 50, and the card was left with a toast
//  i) an answer the door will not mark (one past its bound: 600 characters typed) is said so in words a learner can
//     act on, its answer shown, and the learner grades it on the bar -- never a dead card and the door's own words
//  j) the owner's answers of 2026-12-11, B: after a typed gap, "Other words that fit" -- nothing of it in the page or
//     the exercise's markdown before the answer; after a right answer after the hint, the control, closed; on a press
//     the pack's other words of the meaning (whatever their first letter), the rating the answer earned and nothing
//     posted; after another word of them typed and meant, the list marks it as the learner's; at a phone's width too
//  g) nothing went wrong: no page error, the checkout's config/ as it was (but the one refusal i) asks for)
//
// Every part runs, and every failed check is listed at the end (a run on the old page shows each of them).
import { counter, hubUp, browserUp, ctxOf, shot, cur, until, SCHED, fileOf } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-wfixp-', 'tests/words_fixes_page_harness.py');
const {B, TMP} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
const ALL = ['meaning', 'bank', 'typed', 'build', 'whole', 'word', 'word_meaning', 'picture_word', 'picture_choice',
             'picture_name', 'match', 'match_pictures'];
const PAIR = {code: 'es', gloss: 'en'};
let browser;

// only the types asked, the rest unticked; the schedules emptied (every word new again) and, where asked, one word due.
// `want`: the new word the first exercise must ask.  A0.8.5 DRAWS THE NEXT NEW WORD (seeded by the day and the pair's
// answers), so another word, written as a review due far ahead with k answers behind it, moves the pair's seed until
// the server's own `next` names it (as tests/words_sentence.mjs)
const LATER = (head, k) => Object.assign(SCHED.learning(head, k), {state: {state: 'review', due: '2099-01-01T09:00:00+00:00',
  step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: '2026-01-10T09:00:00+00:00'}});
async function only(types, extra = {}, due = null, want = null) {
  const r = await env.api('/words/api/settings', {...PAIR, changes: {types_off: ALL.filter(t => !types.includes(t)),
                                                                     direction: 'production', ...extra}});
  if (r.status !== 200) throw Error('the settings were refused: ' + JSON.stringify(r.json));
  const dir = `${TMP}/words/es-en/schedule`;
  try { await Deno.remove(dir, {recursive: true}); } catch (_) {}
  await Deno.mkdir(dir, {recursive: true});
  if (due) await Deno.writeTextFile(`${dir}/${fileOf(due)}`, JSON.stringify(SCHED.learning(due, 1)));
  if (!want) return;
  for (let k = 0; k < 60; k++) {
    await Deno.writeTextFile(`${dir}/${fileOf('sivesi')}`, JSON.stringify(LATER('sivesi', k)));
    const got = (await env.api('/words/api/next', {...PAIR, filter: {}})).json;
    if (got && got.unit === want) return;
  }
  throw Error(`the new word ${want} was never drawn`);
}
async function study(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/es-en/study`);
  await until(() => cur(page), 10000, 'the first exercise of ' + label);
  return page;
}
const resultText = page => page.locator('#study-result').textContent().catch(() => '');
async function verdictIs(page, re) {
  try {
    await until(() => resultText(page).then(t => re.test(t)), 8000, 'the verdict ' + re);
    return true;
  } catch (_) { return false; }
}
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}

try {
  browser = await browserUp();
  const ctx = await ctxOf(browser, B, 'desk');

  await part('a) 11 credits (c): the lowest sentences the door may use, said truly', async () => {
    const page = await ctx.newPage();
    env.watch(page, 'pair page');
    await page.goto(`${B}/words/es-en/`);
    await page.locator('.wd-settings summary').click();
    const first = await page.locator('.wd-settings [data-setting="lowest_source"] select option').first().textContent();
    check(first === 'Only sentences a person translated directly', 'its first value is every direct translation by a person: ' + first);
    check(!/Tatoeba/.test(first), 'and does not name Tatoeba alone');
    await page.close();
  });

  await part('b) 4 picture-meaning: no pictogram beside "Choose the meaning" before the answer; it comes after', async () => {
    await only(['meaning'], {}, null, 'mama');
    const page = await study(ctx, 'meaning');
    const r = await cur(page);
    check(r.form === 5 && r.unit === 'mama', `mama, a meaning choice (form ${r.form}, ${r.unit})`);
    check(r.after && r.after.picture === 2317, 'the server holds its pictogram for after the answer: ' + JSON.stringify(r.after && r.after.picture));
    check(await page.locator('#study-stage img[src*="/arasaac/"]').count() === 0, 'no pictogram in the exercise before the answer');
    check(await page.locator('[data-wd-after-picture]').count() === 0, 'none beside it either');
    check(!/Pictogram 2317/.test(await page.locator('#study-stage .footnotes').textContent().catch(() => '')),
          'and the line under it credits none yet');
    await shot(page, 'fixes-b-before');
    await page.locator('#study-stage .ex-option').first().click();
    await page.locator('#btn-check').click();
    await until(() => page.locator('#study-result').isVisible(), 8000, 'the verdict');
    const pic = page.locator('[data-wd-after-picture] img');
    check(await pic.count() === 1 && /\/arasaac\/2317\.png$/.test(await pic.getAttribute('src') || ''), 'after the answer: its pictogram, with the feedback');
    if (await pic.count()) {
      await until(() => pic.evaluate(x => x.complete && x.naturalWidth > 1), 5000, 'the picture loaded');
      const pb = await pic.boundingBox(), rb = await page.locator('#study-result').boundingBox();
      check(pb && rb && pb.y >= rb.y + rb.height - 1, 'under the verdict');
    }
    check(/Pictogram 2317/.test(await page.locator('#study-stage .footnotes').textContent().catch(() => '')),
          'and the line under the exercise credits it now');
    await shot(page, 'fixes-b-after');
    await page.close();
  });

  await part('c) 18 source-note: the entry\'s name waits for the answer', async () => {
    await only(['bank'], {}, 'tilo');
    const page = await study(ctx, 'source note');
    const r = await cur(page);
    check(r.unit === 'tilo' && r.form === 1, `tilo, a blank from a bank (form ${r.form}, ${r.unit})`);
    const before = await page.locator('#study-stage .footnotes').textContent().catch(() => '');
    check(/Wiktionary/.test(before) && !/tilo/.test(before), 'before the answer the line names Wiktionary, not the entry: ' + before.trim());
    await page.locator('#btn-check').click();
    await until(() => page.locator('#study-result').isVisible(), 8000, 'the verdict');
    const after = await page.locator('#study-stage .footnotes').textContent().catch(() => '');
    check(/Wiktionary, tilo/.test(after), 'after it, the full line: ' + after.trim());
    check(await page.locator('#study-stage .footnotes').count() === 1, 'one line, put in place of the first');
    await page.close();
  });

  await part('d) 14 self-rate: a typed gap missed -- when "I was right" applies, said', async () => {
    await only(['typed']);
    const page = await study(ctx, 'typed gap');
    const r = await cur(page);
    check(r.form === 2 && r.self_rate === 'gap', `a typed gap, rated by the learner after a miss (form ${r.form}, ${r.self_rate})`);
    await page.locator('#study-stage input').first().fill('zzzz');
    await page.locator('#btn-check').click();
    check(await verdictIs(page, /Not quite/), 'Not quite');
    const said = page.locator('[data-wd-self-rate="gap"]');
    check(await said.count() === 1 && /“I was right”/.test(await said.textContent()) && /gap/.test(await said.textContent()),
          'the page says another word may fill the gap, and that "I was right" is for it: ' + await said.textContent().catch(() => ''));
    check(await page.locator('#btn-override').isVisible() && await page.locator('#btn-override').textContent() === 'I was right',
          '"I was right" is offered');
    await shot(page, 'fixes-d-gap');
    await page.locator('#btn-override').click();
    check(await verdictIs(page, /Counted as right/), 'and it counts the answer as right');
    check(await said.count() === 1, 'the line stays until the next exercise');
    await page.locator('#btn-next').click();
    await until(async () => (await cur(page))?.unit !== 'mama', 8000, 'the next exercise');
    check(await page.locator('[data-wd-self-rate]').count() === 0, 'and goes with it');
    await page.close();
  });

  await part('e) 13 fold: right but for an accent -- "Right — mind the spelling", the answer as written', async () => {
    await only(['typed'], {}, null, 'mama');
    const page = await study(ctx, 'spelling');
    const r = await cur(page);
    check(r.form === 2 && r.answer === 'mama', `a typed gap, mama (form ${r.form}, ${r.answer})`);
    await page.locator('#study-stage input').first().fill('mamá');
    await page.locator('#btn-check').click();
    check(await verdictIs(page, /^Right — mind the spelling\./), 'Right — mind the spelling: ' + await resultText(page));
    check(await page.locator('#study-result [data-wd-answer]').textContent().catch(() => '') === 'mama', 'the answer shown as it is written');
    check(await page.locator('#study-result').getAttribute('class').then(c => /\bok\b/.test(c)), 'counted as right');
    const sched = JSON.parse(await Deno.readTextFile(`${TMP}/words/es-en/schedule/${fileOf('mama')}`));
    const last = sched.history[sched.history.length - 1];
    check(last.result === 'right', 'written as right: ' + last.result);
    await shot(page, 'fixes-e-spelling');
    await page.close();
  });

  await part('f) 14 self-rate: a sentence built in another order -- "I was right" said', async () => {
    await only(['build'], {build_sentence: true});
    const page = await study(ctx, 'build');
    const r = await cur(page);
    check(r.form === 3 && r.self_rate === 'order', `build the sentence, rated by the learner after a miss (form ${r.form}, ${r.self_rate})`);
    // the pieces put in the order they are drawn, last first: not the stored order
    await page.locator('#btn-check').click();
    check(await verdictIs(page, /Not quite/), 'Not quite: ' + await resultText(page));
    const said = page.locator('[data-wd-self-rate="order"]');
    check(await said.count() === 1 && /order/.test(await said.textContent()) && /“I was right”/.test(await said.textContent()),
          'the page says a sentence may be built in another order, and that "I was right" is for it: ' + await said.textContent().catch(() => ''));
    await shot(page, 'fixes-f-order');
    await page.close();
  });

  await part('h) the marker\'s bound: "Type the word" with 126 accepted answers is marked', async () => {
    await only(['word'], {}, 'hablar');
    const page = await study(ctx, 'many answers');
    const r = await cur(page);
    const n = (r.accept || []).length;
    check(r.form === 6 && r.answer === 'hablar' && n > 50, `"Type the word" for hablar, ${n} accepted (form ${r.form}, ${r.answer})`);
    const judged = page.waitForResponse(x => x.url().endsWith('/words/api/judge'));
    await page.locator('#study-stage input').first().fill('rehablamos');
    await page.locator('#btn-check').click();
    const res = await judged;
    check(res.status() === 200, 'the door marks it: ' + res.status());
    check(await verdictIs(page, /^Right\./), 'Right: ' + await resultText(page));
    check(!(await page.locator('.wd-toast').isVisible().catch(() => false)), 'no toast');
    const sched = JSON.parse(await Deno.readTextFile(`${TMP}/words/es-en/schedule/${fileOf('hablar')}`));
    const last = sched.history[sched.history.length - 1];
    check(last.result === 'right', 'written as right: ' + last.result);
    await shot(page, 'fixes-h-many-answers');
    await page.close();
  });

  await part('i) an answer the door will not mark: said so, the answer shown, graded by the learner', async () => {
    await only(['word'], {}, 'hablar');
    const page = await study(ctx, 'refused');
    const r = await cur(page);
    check(r.form === 6 && r.answer === 'hablar', `"Type the word" for hablar (form ${r.form}, ${r.answer})`);
    const judged = page.waitForResponse(x => x.url().endsWith('/words/api/judge'));
    await page.locator('#study-stage input').first().fill('hablo '.repeat(100));     // 600 characters: past the bound
    await page.locator('#btn-check').click();
    const res = await judged;
    check(res.status() === 400, 'the door refuses it: ' + res.status());
    check(await verdictIs(page, /could not be marked here: compare it with the answer, and say how well you knew it/),
          'the page says so: ' + await resultText(page));
    check(await page.locator('#study-result[data-wd-unmarked]').count() === 1, 'the line says it is unmarked');
    check(await page.locator('#study-result [data-wd-answer]').textContent().catch(() => '') === 'hablar', 'the answer shown');
    const toast = await page.locator('.wd-toast').isVisible().catch(() => false) ?
      await page.locator('.wd-toast').textContent() : '';
    check(!/judge|accept|near/.test(toast), 'not the door\'s own words: ' + JSON.stringify(toast));
    check(await page.locator('#rating-bar [data-rating="good"]').isVisible(), 'the bar to grade it');
    check(await page.locator('#btn-check').isHidden(), 'Check put away: the card is answered');
    await page.locator('#rating-bar [data-rating="good"]').click();
    check(await verdictIs(page, /^Good/), 'graded Good: ' + await resultText(page));
    const sched = JSON.parse(await Deno.readTextFile(`${TMP}/words/es-en/schedule/${fileOf('hablar')}`));
    const last = sched.history[sched.history.length - 1];
    check(last.result === 'self' && last.rating === 'good', `written as the learner graded it: ${last.result}, ${last.rating}`);
    await shot(page, 'fixes-i-unmarked');
    await page.close();
    // the one refusal this part asks for is not an error of the page: taken off the list, and only it
    const asked = e => e.startsWith('refused: ') && (/400 POST .*\/words\/api\/judge$/.test(e) || /status of 400/.test(e));
    check(env.errors.filter(asked).length >= 1, 'the refusal was seen as the page saw it');
    env.errors.splice(0, env.errors.length, ...env.errors.filter(e => !asked(e)));
  });

  await part('j) after a typed gap, the other words that fit (the owner\'s answers of 2026-12-11, B)', async () => {
    for (const kind of ['desk', 'phone']) {
      const c = kind === 'desk' ? ctx : await ctxOf(browser, B, 'phone');
      await only(['typed'], {}, null, 'mama');
      const page = await study(c, 'others ' + kind);
      const posted = [];
      page.on('request', q => { if (q.url().endsWith('/words/api/answer')) posted.push(q.postData()); });
      const r = await cur(page);
      check(r.form === 2 && r.unit === 'mama', `${kind}: a typed gap of mama (form ${r.form}, ${r.unit})`);
      const others = ((r.after || {}).others || []).map(o => o.word).sort();
      check(JSON.stringify(others) === JSON.stringify(['lumo', 'rizo']), `${kind}: the server holds its other words for after the answer: ${others}`);
      // NOTHING OF IT BEFORE THE ANSWER: not in the page's document, not in the exercise's markdown
      const html = await page.evaluate(() => document.documentElement.outerHTML);
      check(!/\brizo\b|\blumo\b/.test(html) && !/rizo|lumo/.test(r.markdown || ''),
            `${kind}: before the answer no word of the list is in the page or the markdown`);
      check(await page.locator('[data-wd-others]').count() === 0, `${kind}: and no control`);
      // the hint, then the right word: right after the hint
      // the exercise's own Hint where its blank has one, else the page's
      const inner = page.locator('#study-stage .ex-hint');
      if (await inner.count() && await inner.first().isVisible()) await inner.first().click();
      else await page.locator('#btn-hint').click();
      await page.locator('#study-stage input').first().fill('mama');
      await page.locator('#btn-check').click();
      check(await verdictIs(page, /^Right, after the hint/), `${kind}: right after the hint: ` + await resultText(page));
      const go = page.locator('[data-wd-others-go]');
      await go.waitFor({timeout: 5000}).catch(() => {});
      check(await go.count() === 1 && (await go.textContent()) === 'Other words that fit', `${kind}: after it, the control says what it opens`);
      check(await go.getAttribute('aria-expanded') === 'false' && await page.locator('[data-wd-others-list]').count() === 0,
            `${kind}: closed until asked`);
      if (kind === 'phone') {
        const gb = await go.boundingBox();
        check(gb && gb.height >= 47, `${kind}: a finger high: ${gb && gb.height}`);
      }
      const sched = await Deno.readTextFile(`${TMP}/words/es-en/schedule/${fileOf('mama')}`);
      const last = JSON.parse(sched).history.slice(-1)[0];
      check(last.result === 'hint', `${kind}: the rating sent is the one the answer earned (${last.result})`);
      const before = posted.length;
      await go.click();
      const items = page.locator('[data-wd-others-list] li');
      await items.first().waitFor({timeout: 5000}).catch(() => {});
      const words = (await page.locator('[data-wd-others-list] .wd-other-word').allTextContents()).sort();
      check(JSON.stringify(words) === JSON.stringify(['lumo', 'rizo']), `${kind}: on a press, the other words, not only the hint's letter: ${words}`);
      check(!words.includes('mama'), `${kind}: the word asked left out`);
      check(/meaning 1/.test(await items.first().textContent()), `${kind}: each with its meaning`);
      check(/Not every one suits every sentence/.test(await page.locator('[data-wd-others-said]').textContent().catch(() => '')),
            `${kind}: and the line that says what they are`);
      await page.waitForTimeout(300);
      check(posted.length === before && await Deno.readTextFile(`${TMP}/words/es-en/schedule/${fileOf('mama')}`) === sched,
            `${kind}: opening it posts nothing and changes no schedule`);
      check(await page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth) === 0, `${kind}: nothing sideways`);
      await shot(page, 'others-' + kind);
      await page.close();
      if (kind === 'phone') await c.close();
    }
    // ANOTHER WORD OF THEM, TYPED AND MEANT: "another word is wanted" (the marking as it was), then "I meant this one"
    await only(['typed'], {}, null, 'mama');
    const page = await study(ctx, 'others typed');
    check((await cur(page)).unit === 'mama', 'mama again');
    await page.locator('#study-stage input').first().fill('rizo');
    await page.locator('#btn-check').click();
    check(await verdictIs(page, /another word is wanted/), 'rizo: another word is wanted, as before: ' + await resultText(page));
    check(await page.locator('[data-wd-others]').count() === 0, 'not answered yet: no control');
    await page.locator('#btn-override').click();
    check(await verdictIs(page, /Counted as right/), 'I meant this one: counted as right');
    await page.locator('[data-wd-others-go]').click();
    const mine = page.locator('[data-wd-others-list] li:has([data-wd-other-mine])');
    await mine.first().waitFor({timeout: 5000}).catch(() => {});
    check(await mine.count() === 1 && /rizo/.test(await mine.textContent()), 'the word the learner typed is marked as theirs');
    await page.close();
  });

  console.log('g) nothing went wrong');
  check(env.errors.length === 0, 'no page error, no failed request' + (env.errors.length ? ': ' + env.errors.join(' | ') : ''));
  check(await env.configSame(), 'the checkout\'s config/ as it was');
} finally {
  try { await browser?.close(); } catch (_) {}
  await env.close();
}
if (failed.length) {
  console.log(`\n${failed.length} FAILED:\n  ` + failed.join('\n  '));
  Deno.exit(1);
}
console.log(`\nall ${counter.passed} checks passed`);
