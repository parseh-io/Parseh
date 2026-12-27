// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/app_words_ui_review.mjs
//      FORMS=phone,split  THEMES=light,dark  SHOTS=<dir> (a picture of each page and sheet, per form and theme)
//
// a0.8.5, THE UI REVIEW OF THE WORDS PAGES IN THE APP (TODOs/PROMPT-a0.8.5-words-ui-review.md, part 2 and section
// H): a real device in the app mode (tests/lib/applaunch.mjs: PARSEH_APP=android, the WebView's user agent, a notch and
// a gesture bar), its own words (tests/words_list_harness.py's pack, 60 words studied by a script, two sets of long
// names, a word forgotten), turned through every form dev.shots knows -- phone, phone sideways, tablet, tablet
// sideways, split screen -- in the app's light theme and its dark one (the app keeps its own: localStorage
// parseh_theme).  On each, measured on what is drawn:
//   A2  no Words page and no sheet wider than the screen (the sets' long names are in the pair page's Topic select)
//   D1/D2/D4  the pair page: Study first, one filled button, a set's row its name, Study and More…
//   H3  above 600 px a sheet is at most about 560 px wide and centred; below, the whole width
//   H5  a due word's row: one coloured thing, its time
//   H6  a tablet upright: the pages keep a reading width
//   B2  Forgotten recently from the top of the list
//   X1  "Forget all words…" at the foot of Your words: drawn, a finger's height, its sheet inside the screen
//   G1/H4  after a wrong choice the blank holds the right word; held sideways, the sentence and the verdict are both
//       in view, and the controls beside them say their labels on one line
//   F1  the word keeps its case in a heading
import { startDevice, FORMS as ALL, ROOT, PY } from './lib/applaunch.mjs';
import { check, done, failed, helper, still, until } from './lib/check.mjs';

Deno.chdir(ROOT);
const SHOTS = Deno.env.get('SHOTS') || '';
const errors = [];
// a check that fails is written down and the step goes on (only a thrown error ends a step)
const ok = (v, m) => check(!!v, m);
const same = (a, b, m) => check(JSON.stringify(a) === JSON.stringify(b), m, {got: a, want: b});
async function step(name, fn) {
  try { await fn(); } catch (e) { failed(name + ' -- ' + String(e && e.message || e).split('\n').slice(0, 4).join(' | ')); }
}
const py = async args => (await helper('python ' + args[0], PY, args, {cwd: ROOT})).out;
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const configBefore = await py(['-c', OWN]);

const forms = (Deno.env.get('FORMS') || Object.keys(ALL).filter(f => !ALL[f].extra).join(',')).split(',');
const themes = (Deno.env.get('THEMES') || 'light,dark').split(',');
const dev = await startDevice({tree: 'empty', partner: false, form: forms[0]});
const page = dev.page;
page.on('pageerror', e => errors.push(`${dev.form}: ${e.message}`));
const api = (path, body) => page.evaluate(async ([path, body]) => (await fetch(path, body ? {method: 'POST',
  headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {})).json(), [path, body]);
let WORD = '';
try {
  const DT = dev.tree, PACK = DT + '/corpus/it-en.words.db';
  await py(['tests/words_list_harness.py', 'pack', PACK]);
  await py(['tests/words_list_harness.py', 'studied', DT + '/words', PACK, 'it', 'en', '60']);
  await dev.open('/words/it-en/');
  const rows = (await api('/words/api/list?code=it&gloss=en&order=alpha&limit=60')).rows.filter(r => r.kind === 'studied');
  // a long name, near the store's 60 characters (wordstore.SET_NAME_MAX), in the Topic select and on the set's row
  for (const name of ['In the kitchen', 'Colours and shapes for the weekend trip to the sea']) {
    const made = await api('/words/api/set-make', {code: 'it', gloss: 'en', name});
    if (!made.id) throw Error('the set ' + name + ' was not made: ' + JSON.stringify(made));
    for (const r of rows.slice(0, 4)) await api('/words/api/set-put', {code: 'it', gloss: 'en', id: made.id, word: r.key});
  }
  WORD = rows[0].key;
  await api('/words/api/forget', {code: 'it', gloss: 'en', key: rows[10].key, where: 'everywhere'});

  const W = () => ALL[dev.form].w;
  const shot = async name => { if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/${name}.png`}); } };
  // the page at rest: its height, its place and its words standing still, no slide going on (an endless animation, a
  // spinner's, is not waited for): a tap on a page still drawing itself lands beside its button
  const atRest = what => still(() => page.evaluate(() => [scrollY, document.scrollingElement.scrollHeight, document.body.innerText.length,
    document.getAnimations().filter(a => a.playState === 'running' && a.effect && a.effect.getComputedTiming().endTime !== Infinity).length]), what, {quiet: 400});
  // a pair's page is drawn at once as this launch last knew it, inert, and again when its server answers (data-last-known,
  // lib/words.js faded): at rest in between, it takes no tap, and the second drawing closes a fold opened from here
  const settle = async ready => {
    await page.waitForFunction(ready, null, {timeout: 30000});
    await page.waitForFunction(() => !document.querySelector('[data-last-known]'), null, {timeout: 30000});
    await atRest('the page drawn');
  };
  const wide = () => page.evaluate(() => [document.scrollingElement.scrollWidth, document.documentElement.clientWidth]);
  const SHEET = () => page.evaluate(() => {
    const s = [...document.querySelectorAll('.wd-sheet')].find(e => e.getClientRects().length);
    if (!s) return null;
    const r = s.getBoundingClientRect();
    return {left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), vw: innerWidth,
            page: document.scrollingElement.scrollWidth, client: document.documentElement.clientWidth};
  });
  async function sheetOk(name, open) {
    await open();
    await page.waitForFunction(() => [...document.querySelectorAll('.wd-sheet')].some(e => e.getClientRects().length), null, {timeout: 10000});
    const s = await still(SHEET, `${name}: the sheet at rest`, {quiet: 300});
    ok(s.left >= -0.5 && s.right <= s.vw + 0.5 && s.page <= s.client, `${name}: inside the screen (${s.left}..${s.right} of ${s.vw})`);
    if (s.vw > 600) ok(s.w <= 580 && Math.abs(s.left - (s.vw - s.right)) <= 2, `${name}: H3 at most about 560 px wide and centred (${s.w} px, ${s.left}..${s.right} of ${s.vw})`);
    else ok(s.w >= s.vw - 2, `${name}: H3 the whole width below 600 px (${s.w} of ${s.vw})`);
    await shot(name.replace(/[^a-z0-9]+/gi, '-'));
    await page.keyboard.press('Escape');
    await until(async () => !(await SHEET()), `${name}: the sheet closed`, {ms: 10000});
    await atRest(`${name}: the page behind it at rest`);
  }

  /* H1/H2 (a0.8.5): the app's bar names the page and carries the same buttons on every Words page under a pair
     (← and ⌂); at most two page actions; the page's own heading does not say the bar's title again */
  const barOf = () => page.evaluate(() => {
    const b = document.querySelector('.dk-bar'), vis = e => !!e && e.getClientRects().length > 0 && !e.hidden;
    const h = document.querySelector('main h1.idx');
    return b && {title: (b.querySelector('.dk-bar-title') || {}).textContent, back: vis(b.querySelector('[data-dk-bar-item=back]')),
      backTo: (b.querySelector('[data-dk-bar-item=back]') || {}).getAttribute?.('href') || null,
      home: vis(b.querySelector('[data-dk-bar-item=home]')),
      acts: [...b.querySelectorAll('.dk-bar-acts > *')].filter(vis).length,
      heading: vis(h) ? Math.round(parseFloat(getComputedStyle(h).fontSize)) : 0,
      backLine: vis(document.querySelector('.wd-back-line')),
      word: (document.querySelector('main h1.idx .wd-head-word') || {}).textContent || null};
  });
  async function barIs(at, want) {
    const b = await barOf();
    if (!b) return failed(`${at}: the app's bar is there`);
    same(b.title, want.title, `${at}: H1 the bar names the page`);
    ok(b.back && b.home === want.home, `${at}: H2 the bar's buttons: ←${want.home ? ' and ⌂' : ' (the hub: ⌂ would be the same)'} (${JSON.stringify([b.back, b.home])})`);
    if (want.backTo) same(b.backTo, want.backTo, `${at}: H2 ← goes up to ${want.backTo}`);
    ok(b.acts <= 2, `${at}: at most two page actions on the bar (${b.acts})`);
    if (want.heading === 'small') ok(b.heading > 0 && b.heading <= 15, `${at}: H1 the page's heading one small line (${b.heading} px)`);
    else if (want.heading === 'none') ok(!b.heading && !b.backLine, `${at}: H1 no heading or "← …" line saying it again (${b.heading} px, ${b.backLine})`);
    return b;
  }

  for (const form of forms) {
    if (!ALL[form]) throw Error('no such form: ' + form);
    await dev.turn(form);
    for (const theme of themes) {
      const at = `${form} ${theme}`;
      console.log(`\n== ${ALL[form].label}, ${theme}`);
      await dev.open('/words/it-en/');
      await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, theme);

      await step(`${at} the door`, async () => {
        await dev.open('/words/?all');
        await settle(() => document.querySelector('.dk-bar .dk-bar-title'));
        await barIs(`${at} the door`, {title: 'Words', home: false, backTo: '/'});
        await dev.open('/words/it-en/');
      });

      await step(`${at} pair`, async () => {
        await page.reload();
        await settle(() => document.querySelector('[data-wd-levels-card]') && document.querySelector('[data-wl-sets-card]'));
        same(await page.evaluate(() => [document.documentElement.getAttribute('data-app'), document.documentElement.dataset.theme]),
           ['android', theme], `${at}: the app mode, ${theme}`);
        const [sw, cw] = await wide();
        ok(sw <= cw, `${at} pair: A2 no wider than the screen (${sw} <= ${cw})`);
        const d = await page.evaluate(() => {
          const top = s => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
          const fill = getComputedStyle(document.querySelector('[data-study]')).backgroundColor;
          return {order: [top('.wd-studycard'), top('[data-wl-mine]'), top('[data-wd-levels-card]')],
                  filled: [...document.querySelectorAll('main a, main button')].filter(e => e.getClientRects().length && getComputedStyle(e).backgroundColor === fill).map(e => e.textContent.trim()),
                  sets: [...document.querySelectorAll('.wl-setrow')].map(li => [...li.querySelectorAll('.wd-btn')].filter(e => e.getClientRects().length).map(e => e.textContent.trim()).join('+')),
                  reading: Math.round(document.querySelector('#wd-root').getBoundingClientRect().width)};
        });
        ok(d.order[0] < d.order[1] && d.order[1] < d.order[2], `${at} pair: D1 Study, then Your words and sets, then Levels (${d.order.join(', ')})`);
        same(d.filled, ['Study'], `${at} pair: D2 one filled button`);
        same(d.sets, ['Study+Cram…+More…', 'Study+Cram…+More…'], `${at} pair: D4 a set's row: Study, Cram… (a0.8.5) and More…`);
        if (W() >= 700) ok(d.reading <= 760, `${at} pair: H6 a reading width (${d.reading} px)`);
        await barIs(`${at} pair`, {title: 'Words · Italian', home: true, backTo: '/words/?all', heading: 'small'});
        await shot(`app-${form}-${theme}-pair`);
        // a fold opened: its summary covers none of its first line (a0.8.5: a phone's -12px margin put it 4-6 px under)
        const folds = await page.evaluate(() => [...document.querySelectorAll('details.wd-fold')].map(d => {
          const was = d.open; d.open = true;
          const s = d.querySelector(':scope > summary'), n = s && s.nextElementSibling;
          const r = n && n.getClientRects().length ? [s.getBoundingClientRect().bottom, n.getBoundingClientRect().top] : null;
          d.open = was;
          return r && {what: s.textContent.trim().slice(0, 24), over: Math.round((r[0] - r[1]) * 10) / 10};
        }).filter(Boolean));
        ok(folds.length && folds.every(f => f.over <= 0.5),
               `${at} pair: a fold opened covers none of its first line (${JSON.stringify(folds)})`);
        await sheetOk(`${at} the reset sheet`, async () => {
          await page.evaluate(() => { const x = document.querySelector('details.wd-settings'); if (x) x.open = true; });
          await page.locator('[data-wd-reset]').scrollIntoViewIfNeeded(); await page.locator('[data-wd-reset]').tap();
        });
        await sheetOk(`${at} a set's More…`, async () => {
          const m = page.locator('[data-wl-set-more]').first(); await m.scrollIntoViewIfNeeded(); await m.tap();
        });
      });

      await step(`${at} list`, async () => {
        await dev.open('/words/it-en/list');
        await settle(() => document.querySelector('[data-wl-row]') && !document.querySelector('#wl-root[aria-busy]'));
        const [sw, cw] = await wide();
        ok(sw <= cw, `${at} Your words: A2 no wider than the screen (${sw} <= ${cw})`);
        const h = await page.evaluate(() => {
          const accent = (() => { const p = document.createElement('span'); p.style.color = 'var(--accent, #be3455)'; document.body.appendChild(p); const c = getComputedStyle(p).color; p.remove(); return c; })();
          const rows = [...document.querySelectorAll('[data-wl-row]')].filter(r => /today|overdue/.test(r.textContent)).slice(0, 4);
          const row = document.querySelector('[data-wl-row]'), w = row && row.querySelector('.wl-word, a'), due = row && row.querySelector('.wl-due');
          return {rows: rows.map(r => [...r.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim() && !e.closest('button, .wl-word, .wl-w') &&
                    getComputedStyle(e).color === accent).map(e => e.className)),
                  reading: Math.round(document.querySelector('#wl-root').getBoundingClientRect().width),
                  forgottenLine: !!document.querySelector('[data-wl-forgotten-line] button')};
        });
        ok(h.rows.length && h.rows.every(x => x.length === 1 && /wl-due/.test(x[0])), `${at} Your words: H5 a due row has one coloured thing, its time (${JSON.stringify(h.rows.slice(0, 2))})`);
        if (W() >= 700) ok(h.reading <= 760, `${at} Your words: H6 a reading width (${h.reading} px)`);
        await barIs(`${at} Your words`, {title: 'Your words', home: true, heading: 'none'});
        ok(h.forgottenLine, `${at} Your words: B2 the line "1 word forgotten recently · Show it"`);
        await shot(`app-${form}-${theme}-list`);
        await sheetOk(`${at} the filters`, async () => {
          const f = page.locator('[data-wl-filter-open]');
          if (await f.isVisible()) await f.tap(); else await page.evaluate(() => document.querySelector('[data-wl-filter-open]').click());
        });
        // X1: Forget all words… at the foot
        const all = page.locator('[data-wl-forget-all]');
        await all.scrollIntoViewIfNeeded();
        const box = await all.boundingBox();
        ok(box && box.height >= 48 && box.x >= 0 && box.x + box.width <= W(), `${at} Your words: X1 "Forget all words…" drawn at the foot, a finger's height (${box && Math.round(box.height)} px)`);
        await shot(`app-${form}-${theme}-forget-all`);
        await sheetOk(`${at} Forget all words…`, () => all.tap());
        // B2: the line chooses Forgotten recently, and the word is in view
        await page.evaluate(() => scrollTo(0, 0));
        await page.locator('[data-wl-forgotten-line] button').tap();
        const inView = await page.waitForFunction(() => { const s = document.querySelector('[data-wl-forgotten]'); if (!s || s.hidden) return false;
          const r = s.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight - 40; }, null, {timeout: 8000}).then(() => true, () => false);
        ok(inView, `${at} Your words: B2 Forgotten recently in view from the top of the list`);
      });

      await step(`${at} word`, async () => {
        await dev.open(`/words/it-en/word/${WORD}`);
        await settle(() => document.querySelector('[data-wl-sets] [data-wl-set-open]'));
        const [sw, cw] = await wide();
        ok(sw <= cw, `${at} a word's page: A2 no wider than the screen (${sw} <= ${cw})`);
        const c = await page.evaluate(() => { const h = document.querySelector('main h1'); const w = h && (h.querySelector('[lang]:not(a)') || h.lastElementChild); return w ? getComputedStyle(w).textTransform : 'no heading'; });
        ok(c === 'none' || c === 'no heading', `${at} a word's page: F1 the word keeps its case (${c})`);
        const wb = await barIs(`${at} a word's page`, {title: await page.evaluate(() => document.querySelector('main h1.idx .wd-head-word').textContent), home: true, heading: 'none'});
        ok(wb && wb.word, `${at} a word's page: the bar's title is the word`);
        await shot(`app-${form}-${theme}-word`);
        await sheetOk(`${at} Forget this word`, async () => { const f = page.locator('[data-wl-forget]:not([data-unit])'); await f.scrollIntoViewIfNeeded(); await f.tap(); });
        await sheetOk(`${at} Add to a set`, async () => { const f = page.locator('[data-wl-set-open]'); await f.scrollIntoViewIfNeeded(); await f.tap(); });
      });

      await step(`${at} study`, async () => {
        await dev.open('/words/it-en/study');
        await settle(() => document.querySelector('.dk-bar .dk-bar-title'));
        await barIs(`${at} studying`, {title: 'Study', home: true});
        let met = false;
        for (let k = 0; k < 14 && !met; k++) {
          await settle(() => document.querySelector('#study-stage .exercise') || !document.querySelector('#study-done').hidden);
          const [sw, cw] = await wide();
          if (k === 0) ok(sw <= cw, `${at} studying: A2 no wider than the screen (${sw} <= ${cw})`);
          const blank = page.locator('#study-stage .ex-blank[data-answer]');
          const sub = await page.evaluate(() => { const e = document.querySelector('#study-stage .exercise'); return e && e.dataset.subtype; });
          if (sub === 'fill-blanks' && await blank.count() === 1 && await page.locator('#study-stage .ex-bank .ex-item').count()) {
            const ans = await blank.getAttribute('data-answer');
            const right = (await page.locator(`#study-stage .ex-item[data-item="${ans}"]`).textContent()).trim();
            await blank.scrollIntoViewIfNeeded(); await blank.tap();
            await page.locator(`.ex-cloud [data-pick]:not([data-pick="${ans}"])`).first().tap();
            await page.locator('#btn-check').tap();
            await page.waitForSelector('#study-result:not([hidden])');
            await atRest('the verdict drawn, and scrolled to');
            const g = await page.evaluate(() => {
              // in view: below every bar that stands at the top (the app's .dk-bar, the page's own), above the foot
              let roof = 0;
              for (const t of document.querySelectorAll('.dk-bar, .m-topbar, .topbar')) {
                const cs = getComputedStyle(t), r = t.getBoundingClientRect();
                if ((cs.position === 'sticky' || cs.position === 'fixed') && r.height && r.top <= 1) roof = Math.max(roof, r.bottom);
              }
              const inView = e => { const r = e.getBoundingClientRect(); return r.top >= roof - 1 && r.bottom <= innerHeight; };
              const b = document.querySelector('#study-stage .ex-blank[data-answer]'), s = document.querySelector('#study-stage .wd-sentence'), v = document.querySelector('#study-result');
              const labels = [...document.querySelectorAll('.dk-study-actions .btn, .dk-study-actions button')].filter(e => e.getClientRects().length).map(e => {
                const r = document.createRange(); r.selectNodeContents(e); return [e.textContent.trim(), new Set([...r.getClientRects()].filter(x => x.width > 1).map(x => Math.round(x.top))).size]; });
              return {blank: b.textContent.trim(), right: b.classList.contains('wd-blank-right'), sentence: inView(s), verdict: inView(v), labels};
            });
            same([g.blank, g.right], [right, true], `${at} studying: G1 after a wrong choice the blank holds the right word`);
            ok(g.sentence && g.verdict, `${at} studying: H4 the sentence and the verdict both in view (${g.sentence}, ${g.verdict})`);
            ok(g.labels.every(x => x[1] <= 1), `${at} studying: H4 every control's label on one line (${JSON.stringify(g.labels.filter(x => x[1] > 1))})`);
            await shot(`app-${form}-${theme}-study-wrong`);
            met = true;
          } else {
            const skip = page.locator('#btn-skip');
            if (!(await skip.isVisible())) break;
            const stage = () => page.evaluate(() => document.querySelector('#study-stage').innerHTML + document.querySelector('#study-done').hidden);
            const was = await stage();
            await skip.tap();
            await until(async () => (await stage()) !== was, 'the next exercise after Skip', {ms: 15000});
          }
        }
        ok(met, `${at} studying: a "choose the missing word" exercise was met`);
      });
    }
  }
} finally {
  await dev.close();
}
console.log('\n== nothing went wrong');
await step('end', async () => {
  same(errors, [], 'no page threw');
  same(await py(['-c', OWN]), configBefore, 'the checkout\'s config/ is as it was');
});
done();
