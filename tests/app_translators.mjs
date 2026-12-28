// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TRANSLATORS ON THE DEVICE'S READING HELP (a0.8.3, more translators 5.5), driven through the launcher's harness
   (tests/lib/applaunch.mjs: the device's own server in the app mode, the bridge's stand-in tests/app_bridge.js).

   The translators are the tests' made-up ones, registered by PARSEH_TRANSLATORS alone (tests/fixtures/translators/):
   fixedline (on the server), pageline (in the page), everypair (one download for every pair, non-commercial),
   appline (the app's own: `needs: "app"`, there only where the page has window.ParsehApp.translator).

     * in each of the four forms (phone upright and sideways, tablet upright and sideways): Settings → Reading help,
       Italian glossed in English, one row per translator the device has, in the registry's order -- the app's own
       listed only where the app offers its translator; the one in use said; "Use this one" on another
       (POST /mt/api/prefer), after which ParsehMT.reading in the page is that one's; the shared one's row says it is
       one download for every pair and non-commercial; Persian glossed in Italian (no English) offers the shared one
       and says why the first translator cannot; nothing sideways;
     * the app's own translator chosen: the line comes from the app (the stand-in's table), named;
     * SHOTS=<dir>: the pictures, for a pair with one translator (nothing registered), with three, and a pair
       without English, in the four forms.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_translators.mjs      (SHOTS=<dir> for the pictures) */
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { check, onPage, sleep, done } from './lib/check.mjs';

const SHOTS = Deno.env.get('SHOTS') || '';
const HOME = Deno.env.get('HOME');
const FIX = ROOT + '/tests/fixtures/translators';
// the suite's checks name first, the value second: the toolbox's soft check, the other way round
const expect = (name, ok, detail) => check(!!ok, name, detail === undefined || detail === '' ? undefined : String(detail).slice(0, 900));
// a wait in the page that throws when it is not met (the toolbox's onPage): its timeout is the red
const waitFor = (p, fn, arg, what, ms = 15000) => onPage(p, fn, arg, what, {ms}).then(() => true);
const FOUR = ['phone', 'phone-sideways', 'tablet', 'tablet-sideways'];
const PLINE = 'THE PAGE LINE OF THE MADE-UP TRANSLATOR';

// the Reading help on the device, the language's fold open on `gloss`
async function reading(dev, page, code, gloss) {
  await page.goto(dev.base + '/m/settings/reading/', {timeout: 60000});
  await waitFor(page, c => !!document.querySelector(`#as-reading [data-lang-card="${c}"] select`), code, `the Reading help's ${code} card`, 20000);
  await page.evaluate(([c, g]) => {
    const oth = document.querySelector('[data-other]'); if (oth) oth.open = true;
    const sel = document.querySelector(`[data-lang-card="${c}"] select[data-gloss]`);
    sel.value = g; sel.dispatchEvent(new Event('change', {bubbles: true}));
    document.querySelector(`[data-lang-card="${c}"]`).open = true;
  }, [code, gloss]);
  await sleep(300);
}
const rowsOf = (page, code, gloss) => page.evaluate(([c, g]) =>
  [...document.querySelectorAll(`[data-lang-card="${c}"] [data-item^="model:${c}-${g}"]`)].map(li => ({
    item: li.dataset.item, text: li.textContent.replace(/\s+/g, ' ').trim(), na: li.hasAttribute('data-na'),
    inUse: li.hasAttribute('data-in-use'), use: !!li.querySelector('[data-prefer]'), get: !!li.querySelector('[data-get]'),
    drop: !!li.querySelector('[data-drop]')})), [code, gloss]);
const wide = page => page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
async function picture(page, code, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.evaluate(c => document.querySelector(`[data-lang-card="${c}"]`).scrollIntoView({block: 'start'}), code);
  await sleep(200);
  await page.locator(`[data-lang-card="${code}"]`).screenshot({path: `${SHOTS}/${name}.png`});
}

/* ---------------- the rows and the choice, every made-up translator registered ---------------- */
let dev = await startDevice({form: 'phone', headless: true, run: (Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp') + '/tr-lane2/app-translators',
  env: {PARSEH_TRANSLATORS: [`${FIX}/fixedline.py`, `${FIX}/pageline.py`, `${FIX}/everypair.py`, `${FIX}/appline.py`].join(':')}});
try {
  const mt = dev.tree + '/root/mt';
  for (const id of ['pageline', 'appline']) {
    await Deno.mkdir(`${mt}/${id}`, {recursive: true});
    await Deno.writeTextFile(`${mt}/${id}/it-en`, 'made up\n');
  }
  // the app without its translator: the app's own is not listed
  await reading(dev, dev.page, 'it', 'en');
  let rows = await rowsOf(dev.page, 'it', 'en');
  expect('without the app\'s translator: one row per translator the page can run, the app\'s own left out',
    JSON.stringify(rows.map(r => r.item)) === JSON.stringify(['model:it-en~mozilla', 'model:it-en~fixedline', 'model:it-en~pageline', 'model:it-en~everypair']),
    JSON.stringify(rows.map(r => r.item)));

  // the app WITH its translator (the stand-in's), in each of the four forms
  dev.translator = {table: {'Ciao.': 'THE APP\'S LINE'}};
  for (const form of FOUR) {
    const ctx = await dev.newContext(form);
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', e => errs.push(e.message));
    await reading(dev, page, 'it', 'en');
    rows = await rowsOf(page, 'it', 'en');
    const ids = rows.map(r => r.item.split('~')[1]);
    expect(`${form}: Italian → English, one row per translator, the app's own among them`,
      // OPUS-MT's large models (lib/getopusmt.py), the app's own too: listed, and offered (published 2026-12-11;
      // no PARSEH_OPUSMT_FROM here, so its Get would fetch from Hugging Face: never pressed in this suite)
      JSON.stringify(ids) === JSON.stringify(['mozilla', 'opusmt', 'fixedline', 'pageline', 'everypair', 'appline']), JSON.stringify(ids));
    const by = Object.fromEntries(rows.map(r => [r.item.split('~')[1], r]));
    expect(`${form}: OPUS-MT's row offers its Get, with its size, and no "not published"`,
      by.opusmt && !by.opusmt.na && by.opusmt.get && /MB/.test(by.opusmt.text) && !/not published/.test(by.opusmt.text), by.opusmt && by.opusmt.text);
    expect(`${form}: the one in use says so, the others here offer "Use this one"`,
      by.fixedline.inUse && /In use/.test(by.fixedline.text) && by.pageline.use && by.appline.use && !by.fixedline.use,
      JSON.stringify(rows));
    expect(`${form}: where each runs, its size, its licence`,
      /Runs in the Parseh app/.test(by.appline.text) && /560 MB/.test(by.appline.text) && /150 MB of memory/.test(by.appline.text) &&
      /Runs on the computer Parseh runs on/.test(by.fixedline.text) && /CC0 \(a test fixture\)/.test(by.fixedline.text), by.appline.text);
    expect(`${form}: the shared one is one download for every pair, non-commercial, with its size and Get`,
      /One download for every pair/.test(by.everypair.text) && /non-commercial use only/.test(by.everypair.text) &&
      /1\.4 GB/.test(by.everypair.text) && by.everypair.get, by.everypair.text);
    expect(`${form}: nothing sideways`, !(await wide(page)));
    // PHASE-2 MENDS (a0.8.3): the buttons of an installed row in one column at its end, Remove under "Use this
    // one" on the right (fault 15); the card's "here" every byte it holds (fault 3: "under 1 KB here" with 21 MB
    // and 560 MB beside it); the licence link drawn as its text, not the browser's blue (fault 16)
    const lay = await page.evaluate(() => {
      const li = document.querySelector('[data-item="model:it-en~appline"]'), u = li.querySelector('[data-prefer]'), d = li.querySelector('[data-drop]');
      const a = u.getBoundingClientRect(), b = d.getBoundingClientRect();
      return {sameRight: Math.abs(a.right - b.right) < 2, under: b.top >= a.bottom - 1, h: Math.min(a.height, b.height),
              rightHalf: b.left > li.getBoundingClientRect().left + li.getBoundingClientRect().width / 2};
    });
    expect(`${form}: an installed row's Use this one and Remove in one column at its end, each >= 44 px`,
      lay.sameRight && lay.under && lay.rightHalf && lay.h >= 44, JSON.stringify(lay));
    const fold = await page.locator('[data-lang-card="it"] [data-fold-said]').innerText();
    const here = /([\d.]+) (KB|MB|GB) here/.exec(fold);
    expect(`${form}: the card's summary counts every translator here: ${fold}`,
      here && Number(here[1]) * {KB: 1e3, MB: 1e6, GB: 1e9}[here[2]] >= 560e6, fold);
    const link = await page.evaluate(() => {
      const a = document.querySelector('[data-item="model:it-en~mozilla"] [data-lic] a');
      if (!a) return null;
      const s = getComputedStyle(a), p = getComputedStyle(a.parentElement);
      return {color: s.color, parent: p.color};
    });
    expect(`${form}: Mozilla's licence link is drawn as the text it stands in`, link && link.color === link.parent && link.color !== 'rgb(0, 0, 238)', JSON.stringify(link));
    await picture(page, 'it', `device-${form}-five-translators-it-en`);
    if (form === 'phone') {
      // "Use this one": the page-run one, then the app's own -- each makes the page's next line
      await page.locator('[data-item="model:it-en~pageline"] [data-prefer]').click();
      expect('phone: "Use this one" on the page-run one: it is in use',
        await waitFor(page, () => !!document.querySelector('[data-item="model:it-en~pageline"][data-in-use]'), null, 'the page-run one in use', 10000));
      const a = await page.evaluate(() => ParsehMT.reading('it', 'en', 'Ciao.').then(r => [r.text, r.by.provider]));
      expect('phone: the page\'s next line is the page-run one\'s', JSON.stringify(a) === JSON.stringify([PLINE, 'pageline']), JSON.stringify(a));
      await page.locator('[data-item="model:it-en~appline"] [data-prefer]').click();
      expect('phone: "Use this one" on the app\'s own: it is in use',
        await waitFor(page, () => !!document.querySelector('[data-item="model:it-en~appline"][data-in-use]'), null, 'the app\'s own in use', 10000));
      const b = await page.evaluate(() => ParsehMT.reading('it', 'en', 'Ciao.').then(r => [r.text, r.by.provider]));
      expect('phone: the line comes from the app\'s translator, named', JSON.stringify(b) === JSON.stringify(['THE APP\'S LINE', 'appline']), JSON.stringify(b));
      const calls = await page.evaluate(() => window.__parsehTranslatorCalls || []);
      expect('phone: the app was asked with the text alone', calls.some(c => c[0] === 'translate' && JSON.stringify(c[2]) === '["Ciao."]'), JSON.stringify(calls));
      await page.locator('[data-item="model:it-en~fixedline"] [data-prefer]').click();
      await waitFor(page, () => !!document.querySelector('[data-item="model:it-en~fixedline"][data-in-use]'), null, 'the first translator in use again', 10000);
    }
    await reading(dev, page, 'fa', 'it');
    rows = await rowsOf(page, 'fa', 'it');
    const fa = Object.fromEntries(rows.map(r => [r.item.split('~')[1], r]));
    expect(`${form}: Persian → Italian (no English): the first translator says why, the shared one is offered`,
      fa.mozilla && fa.mozilla.na && /to and from English/.test(fa.mozilla.text) && fa.everypair && fa.everypair.get, JSON.stringify(rows));
    expect(`${form}: Persian → Italian: no "where to turn" while a translator here can have it`, !fa.none, JSON.stringify(rows));
    await picture(page, 'fa', `device-${form}-no-english-fa-it`);
    expect(`${form}: no page error`, !errs.length, errs.join(' | '));
    await ctx.close();
  }
} finally {
  await dev.close();
}

/* ---------------- the pictures: one translator, and three ---------------- */
{
  for (const [label, env] of [['one-translator', {}],
                              ['three-translators', {PARSEH_TRANSLATORS: [`${FIX}/fixedline.py`, `${FIX}/everypair.py`].join(':')}]]) {
    dev = await startDevice({form: 'phone', headless: true, run: (Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp') + '/tr-lane2/app-pictures-' + label, env});
    try {
      // the first translator's Italian model and its engine here, as an install leaves them (bytes made up: only
      // the rows are drawn)
      const made = await new Deno.Command(PY, {cwd: ROOT, args: ['-c', String.raw`
import json, sys
from pathlib import Path
sys.path.insert(0, "lib")
import getmt
mt = Path(sys.argv[1])
(mt / "engine").mkdir(parents=True, exist_ok=True)
for f in getmt.ENGINE_FILES:
    (mt / "engine" / f).write_text("// not an engine", encoding="utf-8")
(mt / "engine" / "meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION}))
d = mt / "it-en"
d.mkdir(exist_ok=True)
names = {"model": "model.bin", "lex": "lex.bin", "vocab": "vocab.spm"}
for n in names.values():
    (d / n).write_bytes(b"x" * 9000000)
(d / "meta.json").write_text(json.dumps({"from": "it", "to": "en", "files": names, "version": "1.0",
    "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE, "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}))
`, dev.tree + '/root/mt']}).output();
      if (!made.success) throw Error(new TextDecoder().decode(made.stderr));
      for (const form of FOUR) {
        const ctx = await dev.newContext(form);
        const page = await ctx.newPage();
        await reading(dev, page, 'it', 'en');
        const n = (await rowsOf(page, 'it', 'en')).length;
        expect(`pictures, ${label}, ${form}: ${n} rows for Italian → English`, n === (label === 'one-translator' ? 1 : 3));
        if (label === 'one-translator') {
          // ONE TRANSLATOR HERE SAYS IT IS IN USE (fault 2), with nothing to choose
          const r1 = (await rowsOf(page, 'it', 'en'))[0];
          expect(`${form}: one translator here: "In use", no "Use this one"`, r1 && r1.inUse && /In use/.test(r1.text) && !r1.use, JSON.stringify(r1));
          // A PAIR NO TRANSLATOR HERE HAS (fault 18): where to turn, said once, with no button
          await reading(dev, page, 'fa', 'it');
          const fr = await rowsOf(page, 'fa', 'it'), none = fr.find(r => r.item.endsWith('~none'));
          expect(`${form}: Persian → Italian with no translator for it: where to turn, no button`,
            none && none.na && /Where to turn/.test(none.text) && /any two of its languages/.test(none.text) && !none.get, JSON.stringify(fr));
        }
        await picture(page, 'it', `device-${form}-${label}-it-en`);
        if (label === 'three-translators') {
          await reading(dev, page, 'fa', 'it');
          await picture(page, 'fa', `device-${form}-${label}-no-english-fa-it`);
        }
        await ctx.close();
      }
    } finally {
      await dev.close();
    }
  }
}

done();
