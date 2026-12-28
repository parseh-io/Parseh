// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP OFFERS WHAT THE BROWSER OFFERS (a0.8.3, TO-DO §4): every pair of the reading help and every ARASAAC
   download.  The app's Settings → Reading help (lib/appsettings.js drawReading) drew one pair per language -- the one
   its shelf is glossed in, English where none -- with no picker, so English glossed in Italian (and every pair but
   one) could not be had, nor the dictionaries and sentences of Arabic's varieties, Chinese's word models or the
   CJKVI components; its pictograms were English only.  Driven through the launcher's harness (tests/lib/applaunch.mjs):

     * at a phone's width, by touch: English unfolded, "Glossed in" Italian picked, the English–Italian sentences
       offered with their size, Get opens the sheet and asks the server for {code: en, gloss: it}; the pictograms'
       Italian ticked, Get asks for the Italian words;
     * THE TWO LISTS COMPARED for every language of lib/languages.json and every language it can be glossed in: the
       app's rows (/m/settings/reading/ on the device, app mode on) against the computer's page
       (/settings/reading-help/ on a second server, app mode OFF, over a copy of the same tree) -- the same rows, each
       in the same state (here, to get, after the dictionary, not available), and each one not available says why
       in words; the same for the shared rows, and for ARASAAC's languages and sizes;
     * the suite's own proof: the comparison finds a row the app leaves out.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_reading_pairs.mjs      (SHOTS=<dir> for screenshots) */
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { check, until, sleep, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const SHOTS = Deno.env.get('SHOTS') || '';
const HOME = Deno.env.get('HOME');
async function waitFor(p, fn, arg, ms = 15000) {
  try { await p.waitForFunction(fn, arg, {timeout: ms}); return true; } catch (_) { return false; }
}
async function tap(p, sel) {
  const r = await p.evaluate(s => { const e = document.querySelector(s); if (!e) return null;
    e.scrollIntoView({block: 'center'}); const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; }, sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel);
  await sleep(80);
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(250);
}
async function shot(p, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
async function darkShot(p, name) {   // the same page in the dark theme, then back
  if (!SHOTS) return;
  const was = await p.evaluate(() => document.documentElement.getAttribute('data-theme'));
  await p.emulateMedia({colorScheme: 'dark'});
  await p.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await shot(p, name + '-dark');
  await p.evaluate(w => w == null ? document.documentElement.removeAttribute('data-theme')
                                  : document.documentElement.setAttribute('data-theme', w), was);
  await p.emulateMedia({colorScheme: 'light'});
}

const run = (Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp') + '/a083-B/reading-pairs-run';
// CHINESE'S WORD MODELS IN THE RUN'S OWN TREE (a0.8.3 phase 2, review-settings 8): pkuseg's folder is PKUSEG_HOME, never
// the person's ~/.pkuseg, which the app's Remove would empty; two stand-in models, as lib/segmenter.py looks for them
const pku = run + '-pkuseg';
try { await Deno.remove(pku, {recursive: true}); } catch (_) {}
for (const [name, files] of [['spacy_ontonotes', ['features.msgpack', 'weights.npz']], ['postag', ['features.pkl', 'weights.npz']]]) {
  await Deno.mkdir(pku + '/' + name, {recursive: true});
  await Deno.writeTextFile(pku + '/' + name + '.zip', 'a stand-in');
  for (const f of files) await Deno.writeTextFile(pku + '/' + name + '/' + f, 'a stand-in');
}
// A DICTIONARY OF OLDER RULES IN THE DEVICE'S OWN dict/ (a0.8.5, the new-collections brief C): the device's server
// reads a dict/ of its tree only where one is there when it starts (tests/cardkit_harness.py), so the tree is made
// here first, as startDevice would make it, and the Persian dictionary written into it, built with `rules` 0
{
  const dtree = run + '/device';
  let made = true;
  try { await Deno.stat(dtree + '/seeded.json'); } catch (_) { made = false; }
  if (!made) {
    const b = await new Deno.Command(PY, {args: ['tests/app_device.py', 'build', dtree, 'seeded'], cwd: ROOT, stdout: 'null'}).output();
    if (!b.success) throw Error('the device tree could not be made: ' + new TextDecoder().decode(b.stderr).slice(-600));
  }
  const DICT = `import os, sqlite3, sys
sys.path.insert(0, "lib")
import lookup
d = sys.argv[1] + "/dict/fa.db"
os.makedirs(os.path.dirname(d), exist_ok=True)
if not os.path.exists(d):
    x = lookup.create(d)
    x.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (1, 'کتاب', 'noun', 'book')")
    x.execute("INSERT INTO form (form, entry_id) VALUES ('کتاب', 1)")
    x.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("built", "2026-12-01"), ("entries", "1"), ("rules", "0")])
    x.commit(); x.close()`;
  const w = await new Deno.Command(PY, {args: ['-c', DICT, dtree], cwd: ROOT}).output();
  if (!w.success) throw Error('the dictionary could not be written: ' + new TextDecoder().decode(w.stderr).slice(-600));
}
const dev = await startDevice({form: 'phone', partner: false, headless: true, run, keep: !!Deno.env.get('KEEP'),
                               env: {PKUSEG_HOME: pku}});
let computer = null;
try {
  /* ---------------- the computer: app mode off, over a copy of the device's tree ---------------- */
  const ctree = run + '/computer';
  try { await Deno.remove(ctree, {recursive: true}); } catch (_) {}
  const made = await new Deno.Command(PY, {args: ['tests/app_device.py', 'build', ctree, 'copy:' + dev.tree], cwd: ROOT}).output();
  if (!made.success) throw Error('the copy failed: ' + new TextDecoder().decode(made.stderr).slice(-600));
  // the app mode off: the computer's server is started without the device's PARSEH_APP* (startDevice gives those to
  // its own child only; this suite's environment has none)
  computer = await startServer({harness: 'tests/app_device.py', args: ['serve', ctree, '{port}'], ready: '/__ready',
                                env: {PKUSEG_HOME: pku}, ms: 90000});
  const cbase = computer.base;
  const cpage = await dev.browser.newPage({viewport: {width: 1280, height: 900}});

  /* ---------------- the app, at a phone's width, by touch: English glossed in Italian ---------------- */
  const asked = [];
  await dev.page.route('**/lookup/api/getcorpus', r => { asked.push(r.request().postDataJSON());
    return r.fulfill({status: 200, contentType: 'application/json', body: '{"ok":true}'}); });
  await dev.page.route('**/settings/api/arasaac/get', r => { asked.push(r.request().postDataJSON());
    return r.fulfill({status: 200, contentType: 'application/json', body: '{"ok":true}'}); });
  const openReading = async () => {
    await dev.open('/m/settings/reading/');
    await waitFor(dev.page, () => document.querySelector('#as-reading [data-lang-card="en"]') &&
                                  document.querySelector('#as-reading [data-ar-pick] [data-ar-go] button'), null, 20000);
    await sleep(500);   // the Reading help draws twice (the page, then the status it asks for): rows are read after the second
  };
  await openReading();
  if (!(await dev.page.evaluate(() => document.querySelector('[data-lang-card="en"]').open)))
    await tap(dev.page, '[data-lang-card="en"] > summary');
  const before = await dev.page.evaluate(() => [...document.querySelectorAll('[data-lang-card="en"] [data-item]')].map(e => e.dataset.item));
  await dev.page.selectOption('[data-lang-card="en"] select[data-gloss="en"]', 'it');
  await sleep(300);
  const enit = await dev.page.evaluate(() => {
    const c = document.querySelector('[data-lang-card="en"]');
    const li = c.querySelector('[data-item="corpus:en-it"]');
    return {open: c.open, items: [...c.querySelectorAll('[data-item]')].map(e => e.dataset.item),
            text: li ? li.textContent.replace(/\s+/g, ' ').trim() : '', get: !!(li && li.querySelector('[data-get]')),
            model: !!c.querySelector('[data-item^="model:en-it"]'),
            wide: document.documentElement.scrollWidth > window.innerWidth + 1};
  });
  check(!before.includes('corpus:en-it'), 'en-it: before the pick, English glossed in English offered no English–Italian sentences (the picker was the way): ' + before.join(' '));
  check(enit.open && enit.get && /English–Italian/.test(enit.text) && /MB/.test(enit.text) && enit.model && !enit.wide,
    'en-it: after "Glossed in" Italian, the English–Italian sentences are offered, with their size and a Get', JSON.stringify(enit));
  await shot(dev.page, 'app-reading-en-it');
  dev.setFree(16e9);
  await tap(dev.page, '[data-item="corpus:en-it"] [data-get]');
  await waitFor(dev.page, () => document.querySelector('.dk-sheet.dk-in [data-room]'), null, 5000);
  const sheet = await dev.page.evaluate(() => document.querySelector('.dk-sheet.dk-in').textContent.replace(/\s+/g, ' '));
  await shot(dev.page, 'app-reading-en-it-sheet'); await darkShot(dev.page, 'app-reading-en-it-sheet');
  // A DEVICE IS OFFERED NO COLLECTION FROM OUTSIDE TATOEBA (a0.8.5, the new-collections brief E4): nothing on it reads
  // them; its sheet takes Tatoeba's sentences only and says why, where the computer offers the pair's collections
  const planOf = async base => (await (await fetch(base + '/lookup/api/plan', {method: 'POST', headers: {'Content-Type':
    'application/json', ...(base === dev.base ? {Cookie: dev.cookie || ''} : {})}, body: JSON.stringify({kind: 'corpus', key: 'en-it'})})).json());
  const cplan = await planOf(cbase);
  const dsheet = await dev.page.evaluate(() => ({note: (document.querySelector('.dk-sheet.dk-in [data-device-note]') || {}).textContent || '',
    boxes: document.querySelectorAll('.dk-sheet.dk-in [data-coll]').length,
    tatoeba: !!document.querySelector('.dk-sheet.dk-in [data-tatoeba]')}));
  check((cplan.collections || []).length > 0,
    'E4: the computer offers en-it collections from outside Tatoeba (' + (cplan.collections || []).map(x => x.key).join(', ') + ')', JSON.stringify(cplan).slice(0, 300));
  // the device's own plan, raw, from its server: what a Get there would fetch
  const dplan = (await dev.devicePost('/lookup/api/plan', {kind: 'corpus', key: 'en-it'})).body || {};
  console.log('  E4 raw: the device\'s plan for en-it: collections ' + JSON.stringify((dplan.collections || []).map(x => [x.key, x.ticked])) +
              ', note ' + JSON.stringify(dplan.collections_note || ''));
  check(Array.isArray(dplan.collections) && dplan.collections.length === 0,
    'E4: the device\'s plan holds no collection: a Get there fetches Tatoeba\'s sentences only', JSON.stringify(dplan).slice(0, 400));
  check(dsheet.boxes === 0 && dsheet.tatoeba && /the other collections serve the practice packs a computer builds/.test(dsheet.note),
    'E4: the device\'s sheet offers none, takes Tatoeba\'s sentences and says why in one line',
    JSON.stringify(dsheet));
  await sleep(450);
  await dev.page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].find(b => /^Get/.test(b.textContent.trim())).setAttribute('data-t', '1'));
  await tap(dev.page, '.dk-sheet.dk-in [data-t]');
  try { await until(() => asked.some(b => b && b.code === 'en' && b.gloss === 'it'), 'the server asked for en-it', {ms: 5000}); }
  catch (_) { /* no ask in 5 s: the check below is the red, and shows what was asked */ }
  // its title keeps the names' capitals (review-settings 4): never "Get sentences people translated · english–italian"
  check(/Get sentences people translated · English–Italian/.test(sheet), 'en-it: the sheet\'s title is "Get sentences people translated · English–Italian"', sheet.slice(0, 120));
  check(/MB/.test(sheet) && asked.some(b => b && b.code === 'en' && b.gloss === 'it'),
    'en-it: the sheet says the size, and Get asks the server for {code: "en", gloss: "it"}', sheet.slice(0, 200) + ' | ' + JSON.stringify(asked));

  // the pictograms: Italian ticked as well as English, Get asks for both
  await openReading();
  await dev.page.evaluate(() => document.querySelector('[data-ar-pick]').scrollIntoView({block: 'start'}));
  await tap(dev.page, '[data-ar-lang="it"] label');
  await waitFor(dev.page, () => document.querySelector('[data-ar-tick="it"]').checked &&
                                document.querySelector('[data-ar-go] [data-get-arasaac]'), null, 8000);
  await sleep(600);   // the tick's redraw of the row over before its picture (SHOTS) and the tap on its Get
  await shot(dev.page, 'app-reading-pictograms');
  await tap(dev.page, '[data-ar-go] [data-get-arasaac]');
  await waitFor(dev.page, () => document.querySelector('.dk-sheet.dk-in [data-room]'), null, 5000);
  await sleep(450);
  await dev.page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].find(b => /^Get/.test(b.textContent.trim())).setAttribute('data-t', '1'));
  await tap(dev.page, '.dk-sheet.dk-in [data-t]');
  try { await until(() => asked.some(b => b && Array.isArray(b.locales)), 'the server asked for pictograms', {ms: 5000}); }
  catch (_) { /* no ask in 5 s: the check below is the red, and shows what was asked */ }
  const arGet = asked.find(b => b && Array.isArray(b.locales));
  check(arGet && arGet.locales.includes('it') && arGet.locales.includes('en'),
    'pictograms: Italian ticked, Get asks for the English and the Italian words', JSON.stringify(asked));

  /* ---------------- a0.8.5, the new-collections brief: his Persian sentences and an older dictionary, on a device ---------------- */
  {
    const MAKE = `import json, os, sqlite3, sys
sys.path.insert(0, "lib")
import corpus, lookup
tree = sys.argv[1]
os.makedirs(tree + "/corpus", exist_ok=True)
p = tree + "/corpus/fa-en.db"
if os.path.exists(p):
    os.unlink(p)
c = corpus.create(p)
six = {"UD_Persian-PerDT": ("UD_Persian-PerDT", 20766, "solo"), "UD_Persian-Seraji": ("UD_Persian-Seraji", 2599, "solo"),
       "commonvoice": ("Mozilla Common Voice", 19161, "solo"), "covost": ("CoVoST 2", 246151, "pairs"),
       "globalvoices": ("Global Voices", 1644, "pairs"), "storybooks": ("African Storybook", 692, "pairs")}
for k, (n, s, kind) in six.items():
    c.execute("INSERT INTO coll (key, grp, name, licence, kind, sentences) VALUES (?,?,?,?,?,?)", (k, 1, n, "", kind, s))
st = {k: {"name": n, "state": "taken", "sentences": s} for k, (n, s, _k) in six.items()}
c.executemany("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", [("outside", json.dumps(st)), ("pairs", "23000"),
              ("built", "2026-12-07"), ("lang", "fa"), ("gloss", "en")])
c.commit(); c.close()
`;
    // the same on the computer's copy, which the comparison below reads the browser's rows from
    const made = await new Deno.Command(PY, {args: ['-c', MAKE, dev.tree], cwd: ROOT}).output();
    const madeC = await new Deno.Command(PY, {args: ['-c', MAKE, ctree], cwd: ROOT}).output();
    check(made.success && madeC.success,
      'his Persian sentences are on the device (and the computer beside it)', new TextDecoder().decode(made.stderr).slice(-400));
    await openReading();
    await dev.page.evaluate(() => { const o = document.querySelector('[data-other]'); if (o) o.open = true;
      const c = document.querySelector('[data-lang-card="fa"]'); if (c) c.open = true; });
    await sleep(400);
    const fa = await dev.page.evaluate(() => {
      const li = document.querySelector('[data-lang-card="fa"] [data-item="corpus:fa-en"]');
      const dl = document.querySelector('[data-lang-card="fa"] [data-item="dict:fa"]');
      return {credits: li ? [...li.querySelectorAll('[data-credit]')].map(x => x.dataset.credit) : null,
              text: li ? li.textContent.replace(/\s+/g, ' ') : '', isNew: !!(li && li.querySelector('[data-coll-new]')),
              held: li ? (li.querySelector('[data-held]') || {}).textContent || '' : '',
              rules: dl ? (dl.querySelector('[data-dict-rules]') || {}).textContent || '' : '',
              rebuild: dl ? ((dl.querySelector('[data-rebuild]') || {}).className || '') : '',
              dict: dl ? dl.textContent.replace(/\s+/g, ' ') : 'no row',
              wide: document.documentElement.scrollWidth > window.innerWidth + 1};
    });
    check(JSON.stringify(fa.credits) === JSON.stringify(['tatoeba', 'covost', 'storybooks', 'globalvoices', 'commonvoice', 'UD_Persian-PerDT', 'UD_Persian-Seraji']) &&
      /CC BY 2\.0 FR/.test(fa.text) && /CoVoST 2 · CC0/.test(fa.text),
      'E1 in the app: the Persian–English row credits Tatoeba and his six, Tatoeba first', JSON.stringify(fa));
    check(/271\u2009487 sentence pairs/.test(fa.held) && /Tatoeba 23\u2009000/.test(fa.held), 'E1 in the app: the facts say the total, the parts behind a fold', fa.held);
    check(!fa.isNew, 'A on a device: Mizan is not offered here, so it is never called new', fa.text.slice(0, 300));
    check(/Built by an older Parseh, which read Wiktionary differently: Rebuild/.test(fa.rules) && /dk-primary/.test(fa.rebuild),
      'C in the app: the dictionary of older rules says so, with a primary Rebuild',
      JSON.stringify({rules: fa.rules, rebuild: fa.rebuild, dict: fa.dict}));
    check(!fa.wide, 'nothing wider than the screen');
    // the credits' licence links take the row's ink, light and dark: never the browser's own blue (the review of the pictures)
    for (const scheme of ['light', 'dark']) {
      await dev.page.emulateMedia({colorScheme: scheme});
      const ink = await dev.page.evaluate(s => {
        if (s === 'dark') document.documentElement.setAttribute('data-theme', 'dark');
        const box = document.querySelector('[data-lang-card="fa"] [data-item="corpus:fa-en"] [data-credits]');
        const as = box ? [...box.querySelectorAll('a')] : [];
        const out = {n: as.length, box: box ? getComputedStyle(box).color : '', links: [...new Set(as.map(a => getComputedStyle(a).color))]};
        if (s === 'dark') document.documentElement.removeAttribute('data-theme');
        return out;
      }, scheme);
      check(ink.n > 0 && ink.links.length === 1 && ink.links[0] === ink.box, 'E1 in the app (' + scheme + '): the credits\' links are in the row\'s ink', JSON.stringify(ink));
    }
    await dev.page.emulateMedia({colorScheme: 'light'});
    await dev.page.evaluate(() => document.querySelector('[data-lang-card="fa"] [data-item="corpus:fa-en"]').scrollIntoView({block: 'start'}));
    await shot(dev.page, 'app-reading-fa-en-device');
    await dev.page.evaluate(() => { const d = document.querySelector('[data-lang-card="fa"] [data-held-parts]'); if (d) d.open = true; });
    await shot(dev.page, 'app-reading-fa-en-device-parts'); await darkShot(dev.page, 'app-reading-fa-en-device-parts');
  }

  /* ---------------- a0.8.3 phase 2 (TODOs/phase2/review-settings.md 7, 8) ---------------- */
  await openReading();
  // a row's "· 55 MB" or "· No model" stays with its word: never a "·" ending one line and its word on the next
  const split = await dev.page.evaluate(() => [...document.querySelectorAll('#as-reading [data-lang-card] .as-nw')]
    .filter(e => e.getClientRects().length > 1).map(e => e.closest('li').textContent.replace(/\s+/g, ' ').slice(0, 60)));
  check(split.length === 0, 'rows: no "·" left at the end of a line, its word on the next', split.join(' | '));
  // Chinese's word models have their Remove, as every row that is here; it asks first, and takes them off the device
  await dev.page.evaluate(() => { const o = document.querySelector('[data-other]'); if (o) o.open = true;
    const c = document.querySelector('[data-lang-card="zh"]'); if (c) c.open = true; });
  await sleep(300);
  const wm = '[data-lang-card="zh"] [data-item="words:zh"]';
  const hasRemove = await dev.page.evaluate(s => !!document.querySelector(s + ' [data-drop]'), wm);
  check(hasRemove, 'Chinese: Word models, here, have a Remove', await dev.page.evaluate(s => (document.querySelector(s) || {}).textContent, wm));
  if (hasRemove) {
    await tap(dev.page, wm + ' [data-drop]');
    await waitFor(dev.page, () => [...document.querySelectorAll('.dk-sheet.dk-in button, .dk-dialog button, [role=dialog] button')]
      .some(b => b.textContent.trim() === 'Remove'), null, 5000);
    const asks = await dev.page.evaluate(() => (document.querySelector('.dk-sheet.dk-in, [role=dialog]') || {}).textContent || '');
    await dev.page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in button, .dk-dialog button, [role=dialog] button')]
      .find(b => b.textContent.trim() === 'Remove').setAttribute('data-t', '1'));
    await tap(dev.page, '[data-t="1"]');
    await waitFor(dev.page, s => document.querySelector(s + ' [data-get]'), wm, 15000).catch(() => {});
    let gone = true;
    try { await Deno.stat(pku + '/spacy_ontonotes.zip'); gone = false; } catch (_) {}
    check(/divided by hand/.test(asks) && gone && await dev.page.evaluate(s => !!document.querySelector(s + ' [data-get]'), wm),
      'Chinese: Remove asked first, saying what goes with them, then took the models off the device and offers Get', asks.slice(0, 160));
  }

  // review-settings 10: in dark, an unticked box takes the palette (color-scheme dark), never a bright white square
  await dev.page.emulateMedia({colorScheme: 'dark'});
  await dev.page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await sleep(300);
  const boxes = await dev.page.evaluate(() => [...document.querySelectorAll('#as-reading [data-ar-pick] input[type=checkbox]')]
    .filter(b => !b.checked).slice(0, 3).map(b => getComputedStyle(b).colorScheme));
  check(boxes.length > 0 && boxes.every(c => /dark/.test(c)), 'dark: the unticked pictogram boxes are drawn dark (' + boxes.join(', ') + ')', boxes.join(','));
  await dev.page.emulateMedia({colorScheme: 'light'});
  await dev.page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'));
  // review-settings 34: on a tablet sideways (two panes) the bar says the page's title, never "←" alone
  const vp = dev.page.viewportSize();
  await dev.page.setViewportSize({width: 1280, height: 800});
  await waitFor(dev.page, () => document.querySelector('#as-panes.dk-two'), null, 8000).catch(() => {});
  await sleep(800);   // the bar's title fades in after the panes split (the kit's own transition): read once it is in
  const barTitle = await dev.page.evaluate(() => {
    const b = document.querySelector('.dk-bar'), t = b && b.querySelector('.dk-bar-title');
    return t && getComputedStyle(t).visibility !== 'hidden' && t.getBoundingClientRect().width > 0 ? t.textContent.trim() : '';
  });
  check(barTitle.length > 0, 'tablet sideways: the bar shows a title (' + barTitle + ')', barTitle);
  await dev.page.setViewportSize(vp);
  await sleep(500);   // the panes joined again at the phone's width before the lists are read

  /* ---------------- the two lists, every language, every gloss ---------------- */
  const LANGS = Object.keys(JSON.parse(await Deno.readTextFile(ROOT + '/lib/languages.json'))).filter(k => !k.startsWith('_'));
  await openReading();
  // every card unfolded, "Other languages" too
  await dev.page.evaluate(() => { document.querySelector('[data-other]').open = true;
    document.querySelectorAll('[data-lang-card]').forEach(c => { c.open = true; }); });
  const appRows = await dev.page.evaluate(async langs => {
    const out = {};
    const state = li => li.hasAttribute('data-na') ? 'na' : li.hasAttribute('data-after') ? 'after'
      : li.querySelector('.as-progress') ? 'busy' : li.querySelector('.as-ok') ? 'have' : li.querySelector('[data-get]') ? 'get' : '?';
    const glosses = [...document.querySelector('select[data-gloss]').options].map(o => o.value);
    for (const code of langs) {
      for (const g of glosses) {
        const sel = document.querySelector(`select[data-gloss="${code}"]`);
        if (!sel) { out[code + '/' + g] = null; continue; }
        sel.value = g;
        sel.dispatchEvent(new Event('change', {bubbles: true}));
        const card = document.querySelector(`[data-lang-card="${code}"]`);
        const rows = {};
        card.querySelectorAll('[data-item]').forEach(li => {
          // a0.8.7: the count of meanings is a line both pages draw from /lookup/api/countstate (the browser's from
          // lib/glosscount.js, outside its rows): compared in tests/glosscount_page.mjs, not here
          if (li.dataset.item.startsWith('count:')) return;
          const why = (li.querySelector('[data-why]') || {}).textContent || '';
          rows[li.dataset.item] = state(li) + (state(li) === 'na' || state(li) === 'after' ? (why.trim() ? '+why' : '-why') : '');
        });
        out[code + '/' + g] = rows;
      }
    }
    const shared = {};
    document.querySelectorAll('[data-shared] [data-item]').forEach(li => { shared[li.dataset.item] = state(li); });
    const ar = {langs: {}, sizes: [...document.querySelectorAll('[data-ar-px]')].map(r => Number(r.value))};
    document.querySelectorAll('[data-ar-lang]').forEach(li => {
      ar.langs[li.dataset.arLang] = li.hasAttribute('data-na') ? ((li.querySelector('[data-why]') || {}).textContent.trim() ? 'na+why' : 'na-why')
        : li.querySelector('[data-ar-tick]') ? 'offer' : 'here';
    });
    return {rows: out, shared, ar, glosses};
  }, LANGS);
  await shot(dev.page, 'app-reading-all');

  await cpage.goto(cbase + '/settings/reading-help/');
  await waitFor(cpage, () => document.querySelector('select[data-gloss]'), null, 20000);
  // each Open redraws the page: opened one at a time, until none is left
  await cpage.evaluate(() => { for (let b, n = 0; (b = document.querySelector('[data-open]')) && n < 50; n++) b.click(); });
  await sleep(500);   // the last Open's redraw of the page over before its rows are read
  const webRows = await cpage.evaluate(async ([langs, glosses]) => {
    const out = {};
    const state = r => {
      const st = r.querySelector('.st');
      if (st && st.classList.contains('na')) return 'na';
      if (st && (st.classList.contains('ok') || st.classList.contains('old'))) return 'have';
      if (r.classList.contains('busy')) return 'busy';
      if (r.querySelector('[data-get]')) return 'get';
      return 'after';
    };
    for (const code of langs) {
      for (const g of glosses) {
        const sel = document.querySelector(`select[data-gloss="${code}"]`);
        if (!sel) { out[code + '/' + g] = null; continue; }
        sel.value = g;
        sel.dispatchEvent(new Event('change', {bubbles: true}));
        const rows = {};
        document.querySelectorAll(`#lang-${code} [data-row]`).forEach(r => {
          const s = state(r), why = (r.querySelector('.note') || {}).textContent || '';
          rows[r.dataset.row] = s + (s === 'na' || s === 'after' ? (why.trim() ? '+why' : '-why') : '');
        });
        out[code + '/' + g] = rows;
      }
    }
    const shared = {};
    document.querySelectorAll('.shared [data-row]').forEach(r => { shared[r.dataset.row] = state(r); });
    return {rows: out, shared};
  }, [LANGS, appRows.glosses]);

  await cpage.goto(cbase + '/settings/arasaac/');
  await waitFor(cpage, () => document.querySelector('[data-lang]') && document.querySelector('[data-px]'), null, 20000);
  const webAr = await cpage.evaluate(() => {
    const langs = {};
    document.querySelectorAll('.lang[data-lang]').forEach(d => {
      langs[d.dataset.lang] = d.classList.contains('no') ? ((d.querySelector('.facts') || {}).textContent.trim() ? 'na+why' : 'na-why')
        : d.querySelector('[data-tick]') ? 'offer' : 'here';
    });
    return {langs, sizes: [...document.querySelectorAll('[data-px]')].map(r => Number(r.value))};
  });
  await cpage.close();

  // THE TRANSLATORS THAT RUN A PROGRAM OF THEIR OWN exist on a computer only (lib/translators.py present(): an
  // embedded Python starts no other program), so the browser's page has rows the app's has not: they are left out
  // of the comparison, and the app is held to drawing none of them below
  const COMPUTER_ONLY = /^model:.*~(quickmt|nllb)$/;
  // ... and the other way round: where none of the app's translators has the pair, the app draws one row saying where
  // to turn (a0.8.3 phase 2, the review's fault 18), a row the computer's page needs not, since it can always get one
  const APP_ONLY = /^model:.*~none$/;
  function compare(app, web) {
    const diffs = [];
    const keys = new Set([...Object.keys(app), ...Object.keys(web)]);
    for (const k of keys) {
      const a = app[k], w = web[k];
      if (!a || !w) { diffs.push(`${k}: app ${a ? 'drawn' : 'MISSING'}, browser ${w ? 'drawn' : 'MISSING'}`); continue; }
      for (const id of new Set([...Object.keys(a), ...Object.keys(w)]))
        if (COMPUTER_ONLY.test(id) && !a[id] && w[id]) continue;
        else if (APP_ONLY.test(id) && a[id] === 'na+why' && !w[id]) continue;
        else if (a[id] !== w[id]) diffs.push(`${k} ${id}: app ${a[id] || 'absent'}, browser ${w[id] || 'absent'}`);
    }
    return diffs;
  }
  const d1 = compare(appRows.rows, webRows.rows);
  const combos = Object.keys(webRows.rows).length;
  check(d1.length === 0 && combos === LANGS.length * appRows.glosses.length && LANGS.length >= 12,
    `READING HELP: the app's rows and states equal the browser's for all ${LANGS.length} languages × ${appRows.glosses.length} glosses (${combos} pairs)`, d1.slice(0, 12).join(' | '));
  check(!Object.values(appRows.rows).some(r => Object.keys(r).some(id => COMPUTER_ONLY.test(id))) &&
    Object.values(webRows.rows).some(r => Object.keys(r).some(id => COMPUTER_ONLY.test(id))),
    'READING HELP: the app draws no row of a translator that runs on a computer only, and the browser does');
  check(!JSON.stringify(appRows.rows).includes('-why'),
    'READING HELP: no row the app cannot get is left without its reason in words', JSON.stringify(appRows.rows).match(/"[^"]+":"[a-z]+-why"/g));
  const en = appRows.rows['en/it'] || {};
  check(en['corpus:en-it'] === 'get' && /get|have/.test(en['model:en-it~mozilla'] || ''), 'READING HELP: en-it in the app: the sentences and the model to get',
    JSON.stringify(en));
  const d2 = compare({shared: appRows.shared}, {shared: webRows.shared});
  check(d2.length === 0, 'READING HELP: the rows shared by every language are the same (English synonyms, CJKVI components)', d2.join(' | '));
  const d3 = compare({ar: appRows.ar.langs}, {ar: webAr.langs});
  check(d3.length === 0 && Object.keys(webAr.langs).length === LANGS.length,
    `ARASAAC: the app offers the same languages as the browser, each in the same state (${Object.keys(webAr.langs).length} languages)`, d3.join(' | '));
  check(JSON.stringify(appRows.ar.sizes) === JSON.stringify(webAr.sizes), 'ARASAAC: the same sizes of picture',
    JSON.stringify([appRows.ar.sizes, webAr.sizes]));
  check(!Object.values(appRows.ar.langs).includes('na-why'), 'ARASAAC: a language not offered says why, in words', JSON.stringify(appRows.ar.langs));

  // the suite's own proof: a row the app left out (as before a0.8.3, the en-it sentences) is found
  const broken = JSON.parse(JSON.stringify(appRows.rows));
  delete broken['en/it']['corpus:en-it'];
  check(compare(broken, webRows.rows).some(x => /en\/it corpus:en-it: app absent/.test(x)), 'BROKEN: the comparison finds the en-it sentences left out of the app');
} finally {
  if (computer) await computer.stop();
  await dev.close();
}
done();
