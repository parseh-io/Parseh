// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_bridge_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// A PAIR WITHOUT ENGLISH, AND A COMPOUND IN A SENTENCE, ON THE PAGES (a0.8.4, the Words alignment brief's A, D4-D5 and
// F2, the pages' side), DRIVEN on the real hub over tests/words_bridge_harness.py's tree:
//
//  a) Persian-Italian's card, on a computer (wide and narrow) and in the phone form: before the press, English's
//     material piece by piece (Persian-English and English-Italian sentences, the English dictionary) and Italian's
//     own dictionary for its word forms, with source, licence and sizes (English's 3.43 GB to download, 437 MB kept;
//     Italian's 779 MB, 159 MB), and the total on the button
//  b) a build that fetches, stopped while it gets the second piece: the first piece is kept, the card then lists
//     only the three left
//  c) a build where the English dictionary fails (no network): the pack is built, Italian's is not tried; the card
//     says each is missing and why, once, and the pack's own check gives its numbers alone
//  d) everything here: the build again, and the card says nothing extra (its check's numbers alone)
//  e) the help that is a compound, on دیروز's card: «سفارش دادم» both pieces marked, one line "سفارش دادم — to order";
//     after the answer a tap on either piece opens the compound's entry (سفارش دادن), on a computer and on a phone
//  f) nothing went wrong: no page error, the checkout's config/ as it was
import { run, PY, hubUp, browserUp, ctxOf, shot, cur, verdict, SCHED, fileOf }
  from './lib/words_f_common.mjs';
import { assert, done, eq, failed, sleep, still, until } from './lib/check.mjs';

const HARNESS = 'tests/words_bridge_harness.py';
const env = await hubUp('parseh-wbridge-', HARNESS);
const {B, TMP} = env;
let browser, failure;

const exists = p => Deno.stat(p).then(() => true, () => false);
const text = (page, sel) => page.locator(sel).first().textContent().then(t => (t || '').replace(/\s+/g, ' ').trim());
async function pairPage(ctx, pair, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/${pair}/`);
  await page.waitForSelector('[data-wd-build], [data-levels] li, [data-wd-build-line]', {timeout: 15000});
  return page;
}
const lineOf = page => page.locator('[data-wd-build-line] span').textContent().catch(() => '');

try {
  browser = await browserUp();

  /* ---------------- a) the card before the press ---------------- */
  console.log('a)  Persian-Italian: English\'s material said before the press');
  for (const kind of ['desk', 'narrow', 'phone']) {
    const ctx = await ctxOf(browser, B, kind);
    const page = await pairPage(ctx, 'fa-it', 'fa-it card ' + kind);
    const card = await text(page, '[data-wd-build-bridge]');
    assert(/^Neither language is English, so the build first gets English's material/.test(card), `${kind}: the card says why: “${card.slice(0, 90)}…”`);
    const items = await page.locator('[data-wd-build-bridge] li').allTextContents();
    eq(items.length, 4, `${kind}: four pieces`);
    assert(/^Persian–English sentences \(Tatoeba, CC BY 2\.0 FR;.*\): \d+ MB to download, \d+ MB kept$/.test(items[0]), `${kind}: ${items[0]}`);
    assert(/^English–Italian sentences \(Tatoeba, CC BY 2\.0 FR;.*\): \d+ MB to download, \d+ MB kept$/.test(items[1]), `${kind}: ${items[1]}`);
    eq(items[2], 'The English dictionary (Wiktionary via kaikki.org, CC BY-SA 4.0): 3.43 GB to download, 437 MB kept', `${kind}: the dictionary's line`);
    // the gloss language's own dictionary, for its word forms (the owner, 2026-12-14)
    eq(items[3], 'The Italian dictionary (Wiktionary via kaikki.org, CC BY-SA 4.0), for its word forms: 779 MB to download, 159 MB kept',
       `${kind}: Italian's dictionary's line`);
    const bl = await text(page, '[data-wd-build]');
    assert(/^Build the practice pack · 4\.7 GB$/.test(bl), `${kind}: the button carries the total: “${bl}”`);
    await shot(page, `bridge-a-card-${kind}`);
    await ctx.close();
  }

  /* ---------------- b) a build that fetches, stopped ---------------- */
  console.log('b)  the build fetches English\'s material, and Stop stops it');
  const desk = await ctxOf(browser, B, 'desk');
  {
    const page = await pairPage(desk, 'fa-it', 'fa-it stop');
    await page.locator('[data-wd-build]').click();
    await until(async () => /Getting English's material, 1 of 4: Persian–English sentences/.test(await lineOf(page)), 'the first piece\'s line', {ms: 10000});
    assert(true, 'pressed: the build\'s line says it gets the first piece: ' + await lineOf(page));
    await shot(page, 'bridge-b-fetching');
    await until(async () => /2 of 4: English–Italian/.test(await lineOf(page)), 'the second piece\'s line', {ms: 15000});
    const stop = page.locator('[data-wd-build-stop]');
    await until(() => stop.isVisible(), 'a Stop', {ms: 5000});
    await stop.click();
    await until(async () => !(await page.locator('[data-wd-build-line]').count()), 'the build to stop', {ms: 15000});
    eq([await exists(`${TMP}/corpus/fa-en.db`), await exists(`${TMP}/corpus/en-it.db`), await exists(`${TMP}/dict/en.db`)],
       [true, false, false], 'stopped during the second piece: the first is kept, the rest not fetched');
    eq(await exists(`${TMP}/corpus/fa-it.words.db`), false, 'and no pack was built');
    await page.reload();
    await page.waitForSelector('[data-wd-build]');
    const items = await page.locator('[data-wd-build-bridge] li').allTextContents();
    eq(items.map(x => x.split(' (')[0]), ['English–Italian sentences', 'The English dictionary', 'The Italian dictionary'],
       'the card now lists the three left');
    eq(await text(page, '[data-wd-build-stopped]'), 'The last build was stopped.', 'a Stop is said as stopped');
    eq(await page.locator('.wd-warn', {hasText: 'failed'}).count(), 0, 'not as a failure');
    await shot(page, 'bridge-b-stopped');
    await page.close();
  }

  /* ---------------- c) a piece that fails ---------------- */
  console.log('c)  the dictionary fails: the pack is built without it, and says so once');
  await Deno.writeTextFile(`${TMP}/fail-dictionary-en`, '');
  {
    const page = await pairPage(desk, 'fa-it', 'fa-it fail');
    // what stopped is cleared from the task panel first, so the build's button is the card's
    for (const x of await page.locator('[data-wd-tasks] [data-cancel], [data-wd-tasks] [data-dismiss]').all()) await x.click().catch(() => {});
    await page.locator('[data-wd-build]').click();
    await page.waitForSelector('[data-levels] li', {timeout: 60000});
    await until(async () => !(await page.locator('[data-wd-build-line]').count()), 'the build\'s line to go', {ms: 15000});
    eq(await exists(`${TMP}/corpus/en-it.db`), true, 'the English-Italian sentences came');
    eq(await exists(`${TMP}/dict/en.db`), false, 'the dictionary did not');
    const missed = await text(page, '[data-wd-build-bridge-missed="dictionary:en"]');
    eq(missed, 'The last build went without the English dictionary (no network). The next build tries again.', 'the card says which piece and why');
    // offline is silence: after the English dictionary's "no network" Italian's is not tried, and says so too
    eq(await text(page, '[data-wd-build-bridge-missed="dictionary:it"]'),
       'The last build went without the Italian dictionary (no network). The next build tries again.', 'Italian\'s too, with its reason');
    eq(await exists(`${TMP}/dict/it.db`), false, 'Italian\'s was not fetched');
    const status = (await page.locator('#wd-root').textContent()).replace(/\s+/g, ' ');
    eq((status.match(/without the English dictionary \(no network\)/g) || []).length, 1, 'once');
    const said = await text(page, '[data-wd-check]');
    eq(said, '509 of 875 meanings are words like "non" or "il".',
       'the pack\'s check: the numbers in plain words, its action left to the missed piece\'s line');
    // ONE WAY TO BUILD AGAIN (a0.8.5, the UI review X2): the harness's sentences predate the collections added since,
    // so the card offers "Get the sentences again…", which builds the pack again too -- and says so instead of a second
    // button; with no such offer the build's own button says what the next build gets
    if (await page.locator('[data-get-again-failed], [data-get-again]').count()) {
      eq(await page.locator('[data-wd-build]').count(), 0, 'with "Get the sentences again…" offered, no Build it again beside it');
      eq(await text(page, '[data-wd-again-builds]'), 'Getting the sentences again builds the practice pack again too.',
         'and a line says getting them builds the pack again');
    } else {
      const bl = await text(page, '[data-wd-build]');
      assert(/^Build it again · 4\.2 GB$/.test(bl), 'the button says what the next build gets: ' + bl);
    }
    await shot(page, 'bridge-c-without-dictionary');
    await page.close();
  }

  /* ---------------- c2) the piece got another way: the pack is behind ---------------- */
  console.log('c2) the dictionary got from Settings: the pack built without it is behind');
  await Deno.remove(`${TMP}/fail-dictionary-en`);
  await run(PY, ['-c', `import sqlite3; c = sqlite3.connect(${JSON.stringify(TMP + '/dict/en.db')}); ` +
                 `c.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)"); ` +
                 `c.execute("INSERT INTO meta VALUES ('built', '2026-12-13')"); c.commit()`]);
  {
    const page = await pairPage(desk, 'fa-it', 'fa-it behind');
    const behind = await text(page, '[data-pack-state="behind"]');
    eq(behind, 'The pack is behind: it was built without the English dictionary, which is on this computer now. It still works; build it again to bring it up to date.',
       'behind, in words');
    eq(await text(page, '[data-wd-check]'), '509 of 875 meanings are words like "non" or "il".', 'the check: its numbers alone');
    eq(await text(page, '[data-wd-build-bridge-missed="dictionary:en"]'),
       'The last build went without the English dictionary (no network), which is here now.', 'the missed piece: here now');
    // the practice pack's card alone (the pair chooser above says other pairs' states)
    const card = (await page.evaluate(() => [...document.querySelectorAll('h2')].find(x => x.textContent === 'The practice pack')
      .parentElement.textContent)).replace(/\s+/g, ' ');
    const said = [...card.matchAll(/build it again/gi)].map(m => card.slice(Math.max(0, m.index - 60), m.index + 40));
    // X2, MENDED (a0.8.5, the coordinator): behind for a reason other than its sentences (here a dictionary installed),
    // Build it again is on the card even beside "Get the sentences again…" -- fetching the sentences again just to
    // build is too much to ask -- under the line that says the first does both
    const offered = await page.locator('[data-get-again-failed], [data-get-again]').count() > 0;
    eq(said.length, 2, 'Build it again said by the behind line and by its button: ' + JSON.stringify(said));
    eq(await page.locator('[data-wd-build]').count(), 1, 'behind for a dictionary: Build it again is there' + (offered ? ', beside "Get the sentences again…"' : ''));
    if (offered) eq(await page.locator('[data-wd-again-builds]').count(), 1, 'and the line says getting the sentences builds it again too');
    eq((await page.locator('[data-wd-build-bridge] li').allTextContents()).map(x => x.split(' (')[0]), ['The Italian dictionary'],
       'only Italian\'s dictionary left to get');
    await shot(page, 'bridge-c2-behind');
    await page.close();
  }

  /* ---------------- d) everything here: nothing extra said ---------------- */
  console.log('d)  everything here: the card says nothing extra');
  {
    let page = await pairPage(desk, 'fa-it', 'fa-it all');
    if (await page.locator('[data-wd-build]').count()) await page.locator('[data-wd-build]').click();
    else {
      // X2 (a0.8.5): the card offers only "Get the sentences again…" here (the harness's sentences predate the newer
      // collections); the pack is built again through the page's own door, as its Build it again did
      await env.api('/words/api/build', {code: 'fa', gloss: 'it'});
      await page.close();
      page = await pairPage(desk, 'fa-it', 'fa-it all, building');
    }
    await until(async () => (await page.locator('[data-wd-build-line]').count()) > 0, 'the build\'s line', {ms: 10000});
    await until(async () => !(await page.locator('[data-wd-build-line]').count()), 'the build to end', {ms: 60000});
    await page.waitForSelector('[data-levels] li', {timeout: 20000});
    await still(() => page.locator('#wd-root').textContent(), 'the card redrawn after the build', {quiet: 500});
    eq([await exists(`${TMP}/dict/en.db`), await exists(`${TMP}/dict/it.db`)], [true, true], 'both dictionaries are here');
    eq([await page.locator('[data-wd-build-bridge]').count(), await page.locator('[data-wd-build-bridge-missed]').count()], [0, 0],
       'no line of English\'s material: everything is here');
    if (await page.locator('[data-wd-build]').count()) eq(await text(page, '[data-wd-build]'), 'Build it again', 'and no size on the button');
    else eq(await page.locator('[data-wd-again-builds]').count(), 1, 'and no size: the line says getting the sentences builds it again (X2)');
    eq(await text(page, '[data-wd-check]'), '509 of 875 meanings are words like "non" or "il".', 'the check\'s numbers alone: nothing to do');
    await shot(page, 'bridge-d-all-here');
    await page.close();
    for (const kind of ['phone']) {
      const ctx = await ctxOf(browser, B, kind);
      const p2 = await pairPage(ctx, 'fa-it', 'fa-it all ' + kind);
      eq(await p2.locator('[data-wd-build-bridge]').count(), 0, `${kind}: nothing extra said`);
      await shot(p2, `bridge-d-all-here-${kind}`);
      await ctx.close();
    }
  }

  /* ---------------- e) the help that is a compound ---------------- */
  console.log('e)  «سفارش دادم» on دیروز\'s card: both pieces marked, the tap after the answer opens the compound');
  const meta = JSON.parse((await run(PY, [HARNESS, 'sents', TMP, 'fa', 'en', 'دیروز'])).out);
  const TARGET = 'من دیروز آن را برای او سفارش دادم.';
  assert(meta.some(s => s.src === TARGET), 'دیروز\'s card has the sentence');
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
  const dir = `${TMP}/words/fa-en`;
  const refs = {};
  for (const s of meta) if (s.src !== TARGET) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
  await Deno.mkdir(`${dir}/schedule`, {recursive: true});
  await Deno.writeTextFile(`${dir}/blocked.json`, JSON.stringify({refs}));
  for (const kind of ['desk', 'phone']) {
    const touch = kind !== 'desk';
    let r = null;
    for (let k = 0; k < 60 && !r; k++) {
      await Deno.writeTextFile(`${dir}/schedule/${fileOf('دیروز')}`, JSON.stringify(SCHED.mature('دیروز', k)));
      const got = (await env.api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}})).json;
      if (got && got.unit === 'دیروز' && got.form === 5 && (got.help || []).length) r = got;
    }
    assert(r, `${kind}: the meaning choice of دیروز on its sentence, with a help, was drawn`);
    eq(r.help[0].pieces.map(p => p.word), ['سفارش', 'دادم'], `${kind}: the help is the compound, both pieces`);
    const ctx = await ctxOf(browser, B, kind);
    const page = await ctx.newPage();
    env.watch(page, 'fa help ' + kind);
    await page.goto(`${B}/words/fa-en/study`);
    await until(() => cur(page), 'the exercise', {ms: 10000});
    const helps = page.locator('#study-stage .wd-help');
    eq(await helps.allTextContents(), ['سفارش', 'دادم'], `${kind}: every piece is marked`);
    eq(await helps.evaluateAll(xs => xs.map(x => x.getAttribute('data-wd-compound'))), ['سفارش دادن', 'سفارش دادن'], `${kind}: each the compound's`);
    await (touch ? helps.nth(1).tap() : helps.nth(1).click());
    await until(() => page.locator('.wd-help-says').first().isVisible(), 'the help\'s line', {ms: 5000});
    eq(await text(page, '.wd-help-says'), 'سفارش دادم — to order', `${kind}: one line for the compound, its meaning the sentence's`);
    eq(await helps.evaluateAll(xs => xs.map(x => x.getAttribute('aria-expanded'))), ['true', 'true'], `${kind}: both pieces open together`);
    await shot(page, `bridge-e-help-${kind}`);
    await (touch ? page.locator('#study-stage .ex-option[data-correct="1"]').tap() : page.locator('#study-stage .ex-option[data-correct="1"]').click());
    await (touch ? page.locator('#btn-check').tap() : page.locator('#btn-check').click());
    await verdict(page, /^Right/);
    if (touch) {
      // where the verdict stands after Check on a longer page: just above the bar (lib/words.js verdictInView)
      await sleep(800);
      await page.evaluate(() => {
        const last = document.querySelector('[data-wd-self-rate]') || document.querySelector('#study-result');
        scrollBy(0, last.getBoundingClientRect().bottom - (document.querySelector('.dk-answerbar').getBoundingClientRect().top - 12));
      });
    }
    for (const n of [0, 1]) {
      await page.keyboard.press('Escape');
      await (touch ? helps.nth(n).tap() : helps.nth(n).click());
      const head = await until(() => page.locator('[data-wd-cloud] .wd-cloud-word').first().textContent().catch(() => ''), 'the cloud', {ms: 8000});
      eq(head, 'سفارش دادن', `${kind}: after the answer a tap on ${n ? 'دادم' : 'سفارش'} opens the compound's entry`);
      eq(await helps.evaluateAll(xs => xs.map(x => x.getAttribute('aria-expanded'))), ['true', 'true'], `${kind}: its pieces marked`);
      if (touch) {
        // the tap opens or closes the help's line above the verdict: the verdict and the line under it still end above
        // the fixed answer bar (tests/smart/page/words-study.mjs "the verdict in view"; the builder's app picture had the bar
        // cutting "Not quite. The answer:" in half after a help was tapped)
        await sleep(1200);
        const m = await page.evaluate(() => {
          const bar = document.querySelector('.dk-answerbar').getBoundingClientRect().top;
          const last = document.querySelector('[data-wd-self-rate]') || document.querySelector('#study-result');
          const top = Math.max(0, ...[...document.querySelectorAll('.m-topbar, .topbar')].map(b => b.getBoundingClientRect().bottom));
          return {bar: Math.round(bar), end: Math.round(last.getBoundingClientRect().bottom),
                  piece: Math.round(document.querySelectorAll('#study-stage .wd-help')[0].getBoundingClientRect().top), top: Math.round(top)};
        });
        assert(m.end <= m.bar && m.piece >= m.top, `${kind}: after the tap the verdict ends above the answer bar, the piece below the top bar: ` + JSON.stringify(m));
      }
    }
    await shot(page, `bridge-e-tap-after-${kind}`);
    await ctx.close();
  }

  /* ---------------- e2) a one-word help tapped after the answer, on a phone ---------------- */
  console.log('e2) a help of one word, tapped after the answer: its line opens above the verdict, the verdict stays above the bar');
  {
    let r = null;
    for (let k = 0; k < 60 && !r; k++) {
      await Deno.writeTextFile(`${dir}/schedule/${fileOf('دیروز')}`, JSON.stringify(SCHED.mature('دیروز', k)));
      const got = (await env.api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}})).json;
      if (got && got.unit === 'دیروز' && got.form === 5 && (got.help || []).length) r = got;
    }
    assert(r, 'the meaning choice of دیروز with its help drawn again');
    const ctx = await ctxOf(browser, B, 'phone');
    const page = await ctx.newPage();
    env.watch(page, 'fa one-word help');
    // the same sentence's help as a help of one word (its first piece): what a word that is no compound has
    await page.route('**/words/api/next', async route => {
      const resp = await route.fetch();
      const j = await resp.json();
      for (const h of j.help || []) { delete h.pieces; delete h.compound; }
      await route.fulfill({response: resp, json: j});
    });
    await page.goto(`${B}/words/fa-en/study`);
    await until(() => cur(page), 'the exercise', {ms: 10000});
    const help = page.locator('#study-stage .wd-help');
    eq(await help.allTextContents(), ['سفارش'], 'one word marked');
    await page.locator('#study-stage .ex-option[data-correct="1"]').tap();
    await page.locator('#btn-check').tap();
    await verdict(page, /^Right/);
    await sleep(800);   // the page's own smooth scroll that keeps the verdict in view (lib/words.js) has ended before this one
    await page.evaluate(() => {
      const last = document.querySelector('[data-wd-self-rate]') || document.querySelector('#study-result');
      scrollBy(0, last.getBoundingClientRect().bottom - (document.querySelector('.dk-answerbar').getBoundingClientRect().top - 12));
    });
    await help.tap();
    await until(() => page.locator('.wd-help-says').first().isVisible(), 'the help\'s line', {ms: 5000});
    await sleep(1200);   // as at 1200 ms above: any smooth scroll the opened help line starts has ended before the positions are read
    const m = await page.evaluate(() => {
      const bar = document.querySelector('.dk-answerbar').getBoundingClientRect().top;
      const last = document.querySelector('[data-wd-self-rate]') || document.querySelector('#study-result');
      const top = Math.max(0, ...[...document.querySelectorAll('.m-topbar, .topbar')].map(b => b.getBoundingClientRect().bottom));
      return {bar: Math.round(bar), end: Math.round(last.getBoundingClientRect().bottom),
              word: Math.round(document.querySelector('#study-stage .wd-help').getBoundingClientRect().top), top: Math.round(top),
              res: Math.round(document.querySelector('#study-result').getBoundingClientRect().top), y: Math.round(scrollY),
              said: document.querySelector('#study-result').textContent.trim().slice(0, 30), vh: innerHeight};
    });
    assert(m.end <= m.bar && m.res >= m.top && m.word >= m.top, 'phone: the line opened, the verdict still ends above the answer bar and the word stays in view: ' + JSON.stringify(m));
    // the screen as the learner sees it (a full-page capture lays the fixed bar where the first screen had it)
    if (Deno.env.get('WORDS_SHOTS')) await page.screenshot({path: `${Deno.env.get('WORDS_SHOTS')}/chromium-bridge-e2-one-word-after-screen.png`});
    // (taken first: the full-page capture leaves the page at its top)
    await shot(page, 'bridge-e2-one-word-after');
    await ctx.close();
  }

  /* ---------------- f) nothing went wrong ---------------- */
  eq(env.errors, [], 'no page error');
  assert(await env.configSame(), 'the checkout\'s config/ is untouched');
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  if (failure) console.log(env.log.join('').slice(-4000));
  await env.close();
}
if (failure) failed(String(failure.stack || failure));
done();
