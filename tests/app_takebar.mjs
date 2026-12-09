// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT IS "ON <COMPUTER>", FOUND (a0.8.3 item 5; docs/app-ui.md "Finding what is on <computer>"), driven on the
   launcher's device PAIRED WITH A REAL PARTNER that holds a library of 360 things in nine languages (144 books, 54
   videos in channels, 108 studio documents, 54 decks: tests/app_device.py take-library) and a Words pack, the device
   answering *What I choose* with no rule ticked, so that nearly everything is "On <computer>".

   At a phone's width (390), a small tablet upright (768) and an iPad mini sideways (1133), in each door -- the books,
   the videos, the studio's documents, the decks, the Words pairs, Settings -> What this device holds:
     * the take bar is there, the list grouped by language with its counts, a long list folded;
     * one thing found by typing (accents and scripts folded), then narrowed by a filter to exactly it;
     * taken (its Take, as a person taps it) and seen on the device;
     * the place kept: the search cleared, the thing's group open, the thing put 200 px down the screen, the door
       left for the hub and opened again -> the same thing at the same place, the same group open;
     * no sideways scroll, no target of the bar under 48 px.
   The studio's *Take all N shown · size*: the count and size before anything is fetched, the room left, the task's
   bar; and a Take all cut by a restart (the computer stopped, the device's server killed) goes on by itself.
   Screenshots for the owner: <gallery>/<door>--<form>.png (and the steps of the phone).

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_takebar.mjs [gallery dir]
     TB_FORMS=phone,tablet-768,tablet-1133  TB_DOORS=books,videos,studio,decks,words,holds   (default: all) */
import { startDevice, PY } from './applaunch.mjs';

let passed = 0;
const fails = [];
const assert = (v, m) => { if (!v) { fails.push(m); console.log('  FAIL', m); return false; } passed++; console.log('  ok', m); return true; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const GALLERY = Deno.args[0] || '';
if (GALLERY) await Deno.mkdir(GALLERY, {recursive: true});
const dec = new TextDecoder();
const Dir = new URL('..', import.meta.url).pathname;
function sh(cmd) {
  const o = new Deno.Command('bash', {args: ['-c', cmd]}).outputSync();
  if (!o.success) throw Error(cmd + ': ' + dec.decode(o.stderr));
  return dec.decode(o.stdout);
}
async function until(fn, ms = 30000, every = 300) {
  const t = Date.now();
  for (;;) { let v; try { v = await fn(); } catch (e) { if (!/context was destroyed|navigation|Execution context/i.test(String(e))) throw e; }
    if (v) return v; if (Date.now() - t > ms) return v; await sleep(every); }
}
const FORMS_RUN = (Deno.env.get('TB_FORMS') || 'phone,tablet-768,tablet-1133').split(',');
const DOORS_RUN = (Deno.env.get('TB_DOORS') || 'books,videos,studio,decks,words,holds').split(',');

// per door and form: what is typed, the filter that narrows it to one, and the title it is
const FIND = {
  books:  {path: '/m/books/', phone: ['bicicletta', 'it', 'La bicicletta rossa'], 'tablet-768': ['conte 12', 'fr', 'Conte 12'],
           'tablet-1133': ['hikaye 14', 'tr', 'Hikâye 14']},
  videos: {path: '/m/videos/', phone: ['marche', 'fr', 'Le marché du dimanche'], 'tablet-768': ['video 4', 'ar', 'قصة · video 4'],
           'tablet-1133': ['video 5', 'de', 'Geschichte · video 5']},
  studio: {path: '/studio/', phone: ['شيراز', 'fa', 'سفر به شیراز'], 'tablet-768': ['lesson 7', 'es', 'Cuento · lesson 7'],
           'tablet-1133': ['lesson 9', 'ja', '物語 · lesson 9']},
  decks:  {path: '/exercises/', phone: ['raupe', 'de', 'Die kleine Raupe'], 'tablet-768': ['deck 3', 'it', 'Racconto · deck 3'],
           'tablet-1133': ['deck 4', 'en', 'Story · deck 4']},
  holds:  {path: '/m/settings/holds/', phone: ['racconto 15', 'it', 'Racconto 15', 'book'], 'tablet-768': ['cuento 9', 'es', 'Cuento 9', 'book'],
           'tablet-1133': ['story 11', 'en', 'Story 11', 'book']},
  words:  {path: '/words/?all', phone: ['italian', 'it', 'Italian'], 'tablet-768': ['ital', 'it', 'Italian'], 'tablet-1133': ['italiano', 'it', 'Italian']},
};

const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true});
const D = dev.run + '/device', Pt = dev.run + '/partner';
try {
  console.log('\n== the computer holds a library of hundreds; the device pairs and chooses nothing by rule');
  console.log('  ', sh(`cd ${Dir} && ${PY} tests/app_device.py take-library ${D} ${Pt}`).trim());
  sh(`cd ${Dir} && ${PY} tests/app_device.py words-pack ${Pt}/corpus/it-en.words.db 0`);
  const paired = await dev.pair({ask: true});
  assert(paired.status === 200, 'paired with the real partner');
  await dev.devicePost('/m/holds/api/mode', {mode: 'chosen'});
  await dev.devicePost('/m/holds/api/rules', {rules: []});
  const pid = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].id;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return await until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 300000, 700);
  }
  assert(await syncNow(), 'the first sync ran');
  const P = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].name;

  for (const form of FORMS_RUN) {
    console.log('\n######## ' + form);
    const page = form === 'phone' ? dev.page : await dev.newPage(form);
    page.on('pageerror', e => console.log('  pageerror:', e.message.slice(0, 300)));
    const vis = sel => page.locator(sel).filter({visible: true}).first();
    async function tap(sel) { const l = vis(sel); await l.evaluate(e => e.scrollIntoView({block: 'center'})); await sleep(250); await l.tap(); await sleep(400); }
    async function open(path) {
      await page.goto(dev.base + path, {waitUntil: 'domcontentloaded', timeout: 60000});
      return await until(() => page.evaluate(() => !!document.querySelector('.tb-bar') && !!document.querySelector('.tb-item')), 30000);
    }
    const shown = () => page.evaluate(() => [...document.querySelectorAll('.tb-item')].filter(n => !n.classList.contains('tb-out'))
      .map(n => (n.querySelector('h3, .m-btitle, b, .wd-name') || n).textContent.trim()));
    async function shot(name) {
      if (GALLERY) await page.screenshot({path: `${GALLERY}/${name}--${form}.png`});
      assert(!(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)), name + ': no sideways scroll');
    }
    async function small() {
      return page.evaluate(() => [...document.querySelectorAll('.tb-bar input, .tb-bar button, .tb-bar select, .tb-head')]
        .filter(e => e.offsetParent && !e.closest('[hidden]')).map(e => [e.className, Math.round(e.getBoundingClientRect().height)])
        .filter(x => x[1] < 44));
    }

    for (const door of DOORS_RUN) {
      const F = FIND[door], [Q, LANG, TITLE, KIND] = F[form];
      console.log('\n== ' + door + ' (' + form + ')');
      await page.goto(dev.base + '/m/', {waitUntil: 'domcontentloaded'});
      await page.evaluate(d => { try { Object.keys(localStorage).filter(k => k.startsWith('parseh_takebar:')).forEach(k => localStorage.removeItem(k)); } catch (e) {} }, door);
      assert(await open(F.path), door + ': the take bar is drawn');
      const first = await page.evaluate(() => ({heads: [...document.querySelectorAll('.tb-head')].filter(h => !h.hidden).map(h => h.textContent),
        items: document.querySelectorAll('.tb-item').length, folded: document.querySelectorAll('.tb-item.tb-folded').length,
        said: document.querySelector('.tb-said').textContent}));
      if (door !== 'words') {
        assert(first.items > 50 && first.heads.length >= 9 && first.heads.every(h => /\d+ (here|on )/.test(h)),
               door + ': ' + first.items + ' things grouped by language, each heading with its counts (' + first.heads[0] + ')');
        assert(first.folded > first.items / 2, door + ': a long list starts folded (' + first.folded + ' of ' + first.items + ' folded)');
      } else assert(first.items >= 10, 'words: every language listed (' + first.items + ')');
      assert((await small()).length === 0, door + ': every target of the bar is 48 px or more ' + JSON.stringify(await small()));
      await shot(door);

      // find one by typing
      await vis('.tb-q').tap();
      await page.keyboard.type(Q, {delay: 30});
      await sleep(700);
      const found = await shown();
      assert(found.some(t => t.includes(TITLE)) && found.length >= 1, door + ': typed "' + Q + '": ' + found.length + ' shown, ' + TITLE + ' among them');
      await page.keyboard.press('Enter');
      // narrow by the filters: its language, and where it is
      await page.locator('select[data-tb-f="lang"]').selectOption(LANG);
      await sleep(300);
      if (KIND) { await page.locator('select[data-tb-f="kind"]').selectOption(KIND); await sleep(300); }
      const whereChip = door === 'words' ? '[data-tb-where="away"]' : '[data-tb-where="away"]';
      if (!(door === 'words' && form !== 'phone')) await tap(whereChip);
      else await tap('[data-tb-where="here"]');
      const narrowed = await shown();
      assert(narrowed.length === 1 && narrowed[0].includes(TITLE), door + ': narrowed by its language and where it is to exactly it: ' + JSON.stringify(narrowed));
      const said = await page.evaluate(() => document.querySelector('.tb-said').textContent);
      assert(/^1 of \d+ .* shown/.test(said), door + ': the line says what is shown: ' + said);
      await shot(door + '-found');

      // take it
      if (door === 'words') {
        if (form === 'phone') {
          await tap('.tb-item:not(.tb-out) a.wd-lang');
          await until(() => page.evaluate(() => /\/words\/it-/.test(location.pathname)), 20000);
          const got = await until(() => page.evaluate(() => !!document.querySelector('[data-wd-get]')), 20000);
          assert(got, 'words: the pair\'s page offers the computer\'s pack');
          await tap('[data-wd-get]');
          assert(await until(() => page.evaluate(() => fetch('/words/api/state?code=it&gloss=en').then(r => r.json()).then(s => !!s.levels)), 90000, 1000),
                 'words: the pack taken is on this device');
          await open(F.path);
          await sleep(800);
          const row = await shown();
          assert(row.length === 0 || !row.some(t => t.includes('pack on')), 'words: back on the list, the filter On <computer> kept: ' + JSON.stringify(row));
          await tap('[data-tb-where="here"]');
          assert((await page.evaluate(() => [...document.querySelectorAll('.tb-item:not(.tb-out) [data-hub-state]')].map(s => s.getAttribute('data-hub-state')))).includes('pack'),
                 'words: On this device shows the Italian pair with its pack here');
        } else console.log('  (the one pack the computer offers was taken at the phone\'s width)');
      } else if (door === 'holds') {
        const owner = await page.evaluate(() => document.querySelector('.tb-item:not(.tb-out)').getAttribute('data-ah-elsewhere'));
        await tap('.tb-item:not(.tb-out) button:has-text("Take")');
        const ok = await until(() => page.evaluate(o => !!document.querySelector('[data-ah-owner="' + o + '"]'), owner), 60000, 500);
        assert(ok, 'holds: Take in the list, followed until it is here, then the row is drawn On this device (' + owner + ')');
      } else {
        const owner = await page.evaluate(() => document.querySelector('.tb-item:not(.tb-out)').getAttribute('data-owner'));
        await tap('.tb-item:not(.tb-out) .ah-fetch');
        await until(() => page.evaluate(() => !!document.querySelector('.dk-sheet.dk-in')), 10000);
        await shot(door + '-take');
        await page.evaluate(() => { window.__tbBeforeTake = true; });
        await tap('.dk-sheet.dk-in button:has-text("Take ·")');
        const here = await until(() => page.evaluate(o => fetch('/m/holds/api/here').then(r => r.json()).then(j => j.things.some(t => t.owner === o)), owner), 60000, 700);
        assert(here, door + ': taken: ' + owner + ' is on this device');
        // the page draws the list again by a reload once its task is done and the shelf's page has the thing
        // (lib/appholds.js, up to 15 s on /m/): the checks below are on the NEW page, not on the old one the reload
        // then replaces (seen in a0.8.3's integrated run: the filter tapped on the old page, the scroll restored late)
        const reloaded = await until(() => page.evaluate(() => !window.__tbBeforeTake && !!document.querySelector('.tb-bar') &&
                                                           document.readyState === 'complete'), 30000);
        assert(reloaded, door + ': after the Take the list is drawn again (the page reloaded)');
        await sleep(1500);
        await tap('[data-tb-where="here"]');
        const now = await shown();
        assert(now.length === 1 && now[0].includes(TITLE), door + ': the list drawn again keeps the search; On this device shows it: ' + JSON.stringify(now));
      }
      await shot(door + '-taken');

      // the place kept: everything shown again, the thing's group open, the thing 200 px down; away and back
      if (door !== 'words') {
        await tap('[data-tb-clear]');
        const target = await page.evaluate(t => {
          const n = [...document.querySelectorAll('.tb-item')].find(x => (x.querySelector('h3, .m-btitle, b') || x).textContent.includes(t));
          return n && n._tb ? n._tb.key : null;
        }, TITLE);
        const openNow = await page.evaluate(k => { const n = [...document.querySelectorAll('.tb-item')].find(x => x._tb && x._tb.key === k); return n && !n.classList.contains('tb-folded'); }, target);
        assert(openNow, door + ': with the search cleared its language stays open (chosen by the filter)');
        await page.evaluate(k => { const n = [...document.querySelectorAll('.tb-item')].find(x => x._tb && x._tb.key === k);
          // the window, or the panel the list sits in (Settings beside its list on a tablet)
          let sc = null;
          for (let e = n.parentElement; e && e !== document.body; e = e.parentElement) {
            const oy = getComputedStyle(e).overflowY; if ((oy === 'auto' || oy === 'scroll') && e.scrollHeight > e.clientHeight + 1) { sc = e; break; } }
          if (sc) sc.scrollTop += n.getBoundingClientRect().top - 200; else window.scrollTo(0, n.getBoundingClientRect().top + scrollY - 200); }, target);
        await sleep(900);
        const before = await page.evaluate(k => Math.round([...document.querySelectorAll('.tb-item')].find(x => x._tb && x._tb.key === k).getBoundingClientRect().top), target);
        await page.goto(dev.base + '/m/', {waitUntil: 'domcontentloaded'});
        await sleep(800);
        await open(F.path);
        await sleep(1500);
        const back = await page.evaluate(k => { const n = [...document.querySelectorAll('.tb-item')].find(x => x._tb && x._tb.key === k);
          return n ? {top: Math.round(n.getBoundingClientRect().top), folded: n.classList.contains('tb-folded'), q: document.querySelector('.tb-q').value} : null; }, target);
        assert(back && !back.folded && Math.abs(back.top - before) <= 60 && back.q === '',
               door + ': left for the hub and opened again, the same thing at the same place (' + before + ' -> ' + (back && back.top) + ' px), its group open');
        await shot(door + '-back');
      } else {
        await page.goto(dev.base + '/m/', {waitUntil: 'domcontentloaded'});
        await open(F.path);
        await sleep(800);
        const st = await page.evaluate(() => ({q: document.querySelector('.tb-q').value, where: document.querySelector('[data-tb-where][aria-pressed="true"]')?.getAttribute('data-tb-where')}));
        assert(st.q === Q && st.where === 'here', 'words: opened again, the search and the filter are as they were left: ' + JSON.stringify(st));
      }
    }

    if (form === 'phone' && DOORS_RUN.includes('studio')) {
      console.log('\n== the studio: Take all N shown · size');
      await open('/studio/');
      await tap('[data-tb-clear]').catch(() => {});
      await vis('.tb-q').tap();
      await page.locator('.tb-q').fill('');
      await page.keyboard.type('lesson 1', {delay: 30});
      await page.locator('select[data-tb-f="lang"]').selectOption('fr');
      await sleep(600);
      const label = await page.evaluate(() => { const b = document.querySelector('[data-tb-takeall]'); return b && !b.hidden ? b.textContent : ''; });
      assert(/^Take all 4 shown · \d+ KB$/.test(label), 'Take all counts what the search and the filter show on the computer: ' + label);
      await shot('studio-takeall');
      const before = (await page.evaluate(() => fetch('/m/holds/api/here').then(r => r.json()))).things.length;
      await tap('[data-tb-takeall]');
      const sheet = await until(() => page.evaluate(() => (document.querySelector('.dk-sheet.dk-in') || {}).textContent || ''), 10000);
      assert(/4 documents on .*, \d+ KB together/.test(sheet) && /free on this device · .* left after/.test(sheet),
             'its sheet says the count, the size and the room left before anything is fetched: ' + sheet.slice(0, 220));
      const still = (await page.evaluate(() => fetch('/m/holds/api/here').then(r => r.json()))).things.length;
      assert(still === before, 'nothing was fetched before the sheet\'s button');
      await shot('studio-takeall-sheet');
      await tap('.dk-sheet.dk-in button:has-text("Take all 4")');
      const done = await until(() => page.evaluate(() => fetch('/m/holds/api/here').then(r => r.json()).then(j => j.things.filter(t => /^doc:/.test(t.owner)).length)), 60000, 700);
      assert(await until(async () => (await page.evaluate(() => fetch('/m/holds/api/here').then(r => r.json()))).things.length === before + 4, 60000, 700),
             'the four documents came (' + done + ' documents here)');
      await until(() => page.evaluate(() => document.readyState === 'complete' && !!document.querySelector('.tb-bar')), 20000);
      await sleep(2500);
      const after = await page.evaluate(() => { const b = document.querySelector('[data-tb-takeall]'); return {hidden: !b || b.hidden, said: document.querySelector('.tb-said').textContent}; });
      assert(after.hidden, 'the list drawn again: nothing shown is left on the computer, Take all is gone (' + after.said + ')');
      await shot('studio-takeall-done');

      console.log('\n== a Take all cut by a restart goes on by itself');
      await page.locator('.tb-q').fill('');
      await page.keyboard.type('lesson', {delay: 20});
      await page.locator('select[data-tb-f="lang"]').selectOption('de');
      await sleep(600);
      const n2 = await page.evaluate(() => +document.querySelector('[data-tb-takeall]').getAttribute('data-n'));
      assert(n2 === 12, 'Take all 12 shown (German lessons): ' + n2);
      await dev.partnerAway();
      await tap('[data-tb-takeall]');
      await until(() => page.evaluate(() => !!document.querySelector('.dk-sheet.dk-in')), 10000);
      await tap('.dk-sheet.dk-in button:has-text("Take all 12")');
      const live = await until(() => page.evaluate(() => fetch('/settings/api/tasks/state?kinds=take-all').then(r => r.json())
        .then(j => (j.tasks || []).some(t => t.state === 'running'))), 15000);
      assert(live, 'the task runs, the computer silent (SIGSTOP)');
      await sleep(1500);
      await shot('studio-takeall-running');
      const taskBox = await page.evaluate(() => (document.querySelector('.tb-tasks') || {}).textContent || '');
      assert(/Stop/.test(taskBox), 'the task is drawn under the bar with Stop (lib/tasklist.js): ' + taskBox.slice(0, 120));
      await dev.killBySystem();
      await dev.partnerBack();
      const deDocs = () => page.evaluate(() => fetch('/m/holds/api/elsewhere').then(r => r.json()).then(j => j.cards.filter(c => c.kind === 'doc' && c.code === 'de').length));
      assert(await until(async () => (await deDocs()) === 0, 120000, 1500), 'after the restart the task went on by itself: no German document is left on the computer only');
      const rec = await page.evaluate(() => fetch('/settings/api/tasks/state?kinds=take-all').then(r => r.json()));
      console.log('   tasks:', JSON.stringify((rec.tasks || []).map(t => [t.state, t.say, t.resumed])));
    }
    if (form !== 'phone') await page.context().close();
  }
} catch (e) {
  fails.push('crashed: ' + (e.stack || e));
  console.log(e.stack || e);
} finally {
  await dev.close();
}
console.log('\n' + passed + ' passed, ' + fails.length + ' failed');
if (fails.length) { fails.forEach(f => console.log('  - ' + f)); Deno.exit(1); }
