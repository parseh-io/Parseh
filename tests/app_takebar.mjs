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
import { startDevice, PY } from './lib/applaunch.mjs';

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
  // T5 (the owner, 2026-12-11): the pairing's answer came before the first sync, as here; what the computer held at
  // the pairing is still not "new" at the first look
  const nFirst = await (await fetch(dev.base + '/m/holds/api/new', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  assert(nFirst.ok && nFirst.n === 0, 'right after the pairing nothing on the computer is "new": ' + nFirst.n);
  const P =(await dev.devicePost('/settings/api/devices/state')).body.partners[0].name;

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
      // review 15: the Exercises door counts "exercise decks", the word Settings' Kind filter uses
      if (door === 'decks') assert(/ exercise decks$/.test(first.said), 'decks: the Exercises door counts exercise decks: ' + first.said);
      // review 9: the studio's own count under its list ("2 documents") stands down under the bar's line
      if (door === 'studio') assert(await page.evaluate(() => { const s = document.querySelector('#statusline'); return !s || !s.offsetParent; }),
                                    'studio: its own count line under the list is not shown beside the bar\'s');
      // review 13: every language's row says what there is for it, and a pack on the computer has its Take in the row
      if (door === 'words' && form === 'phone') {
        const rows = await page.evaluate(() => [...document.querySelectorAll('.tb-item')].map(n => ({t: n.textContent.replace(/\s+/g, ' '),
          take: (b => b && b.offsetParent ? Math.round(b.getBoundingClientRect().height) : 0)(n.querySelector('[data-tb-take]'))})));
        assert(rows.every(r => /pack/.test(r.t)), 'words: every row says what there is for its language: ' + JSON.stringify(rows.slice(0, 2).map(r => r.t)));
        const it = rows.find(r => /Italian/.test(r.t));
        assert(it && it.take >= 48 && /Take · \d+ KB/.test(it.t), 'words: the Italian row (a pack on the computer) has its Take in the row, 48 px: ' + JSON.stringify(it));
      }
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
      // review 4: every filter that is on is named in that line (a chip scrolled out of sight on a phone still shows)
      const onSaid = await page.evaluate(() => (document.querySelector('[data-tb-on]') || {}).textContent || '');
      const langName = await page.evaluate(() => { const s = document.querySelector('select[data-tb-f="lang"]'); return s.options[s.selectedIndex].text.split(' · ')[0]; });
      const whereName = door === 'words' && form !== 'phone' ? 'On this device' : 'On ' + P;
      assert(onSaid.includes(langName) && onSaid.includes(whereName), door + ': the line names the filters that are on: ' + onSaid);
      await shot(door + '-found');

      // take it
      if (door === 'words') {
        if (form === 'phone') {
          // review 13: the row's own Take asks for the pack and opens the pair's page, where its coming is drawn
          await tap('.tb-item:not(.tb-out) [data-tb-take]');
          assert(await until(() => page.evaluate(() => /\/words\/it-/.test(location.pathname)), 20000), 'words: the row\'s Take opens the pair\'s page');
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
        await sleep(1200);
        // review 3: the row just taken stays in sight under "On <computer>" (it left the list: "Nothing found among 374 things")
        const st = await page.evaluate(o => ({shown: !!document.querySelector('.tb-item[data-ah-owner="' + o + '"]:not(.tb-out)'),
          said: document.querySelector('.tb-said').textContent}), owner);
        assert(st.shown && !/Nothing found/.test(st.said), 'holds: after its Take the row is still in sight under the filter chosen: ' + JSON.stringify(st));
      } else {
        const owner = await page.evaluate(() => document.querySelector('.tb-item:not(.tb-out)').getAttribute('data-owner'));
        await tap('.tb-item:not(.tb-out) .ah-fetch');
        await until(() => page.evaluate(() => !!document.querySelector('.dk-sheet.dk-in')), 10000);
        // review 17: no sentence of the sheet ends on a bare ⚙ (on a phone it stood alone on a line)
        const sheetText = await page.evaluate(() => document.querySelector('.dk-sheet.dk-in').textContent);
        assert(!sheetText.includes('⚙'), door + ': the Take sheet says where a recording comes from in words: ' + sheetText.slice(0, 160));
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
        // review 3, 21: the filter the person chose stays as it was, and what was taken under it stays in sight there
        const kept = await page.evaluate(() => ({where: (document.querySelector('[data-tb-where][aria-pressed="true"]') || {}).dataset?.tbWhere,
          shown: [...document.querySelectorAll('.tb-item')].filter(n => !n.classList.contains('tb-out')).map(n => (n.querySelector('h3, .m-btitle, b') || n).textContent.trim()),
          said: document.querySelector('.tb-said').textContent}));
        assert(kept.where === 'away' && kept.shown.length === 1 && kept.shown[0].includes(TITLE) && !/Nothing found/.test(kept.said),
               door + ': after the Take, "On <computer>" is still the filter and the thing taken is still in sight: ' + JSON.stringify(kept));
        if (door === 'books' && form === 'phone') {
          // review 16: the shelf's card does not say its title again under it ("La bicicletta rossa — a fable" twice)
          const again = await page.evaluate(() => [...document.querySelectorAll('.tb-item:not(.tb-out) .m-blat')].filter(x => x.offsetParent).map(x => x.textContent));
          assert(again.length === 0, 'books: the taken book\'s card shows its title once: ' + JSON.stringify(again));
        }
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
      // review 8: the line over it says how many of what is shown are on the computer (Take all's count)
      const saidTA = await page.evaluate(() => document.querySelector('.tb-said').textContent);
      assert(saidTA.includes('· 4 on ' + P), 'the line says the 4 of them on the computer: ' + saidTA);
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
      // review 10: its line says how far it is, not its title again; its Stop is a button of the bar's (48 px, rounded)
      const task = await page.evaluate(() => { const r = document.querySelector('.tb-tasks .ptask'); const b = r && r.querySelector('[data-task-do]');
        return r && {title: r.querySelector('b').textContent, line: r.querySelector('.ptask-say').textContent,
                     stop: b && {h: Math.round(b.getBoundingClientRect().height), r: parseFloat(getComputedStyle(b).borderTopLeftRadius)}}; });
      assert(task && task.line !== task.title && /\d+ of 12/.test(task.line), 'the running Take all says how many have come: ' + JSON.stringify(task));
      assert(task && task.stop && task.stop.h >= 48 && task.stop.r >= 10, 'its Stop is the bar\'s own button, 48 px and rounded: ' + JSON.stringify(task && task.stop));
      await dev.killBySystem();
      await dev.partnerBack();
      const deDocs = () => page.evaluate(() => fetch('/m/holds/api/elsewhere').then(r => r.json()).then(j => j.cards.filter(c => c.kind === 'doc' && c.code === 'de').length));
      assert(await until(async () => (await deDocs()) === 0, 120000, 1500), 'after the restart the task went on by itself: no German document is left on the computer only');
      const rec = await page.evaluate(() => fetch('/settings/api/tasks/state?kinds=take-all').then(r => r.json()));
      console.log('   tasks:', JSON.stringify((rec.tasks || []).map(t => [t.state, t.say, t.resumed])));
    }
    if (form === 'phone' && ['books', 'studio', 'decks', 'holds'].every(d => DOORS_RUN.includes(d))) await review(page, tap, open, shot, vis);
    if (form !== 'phone') await page.context().close();
  }

  /* PHASE 2's REVIEW OF THE PICTURES (TODOs/phase2/review-takebar.md): what a fresh pair of eyes found, each driven as
     a person meets it, at a phone's width */
  async function review(page, tap, open, shot, vis) {
    const lum = c => { const m = c.match(/[\d.]+/g).map(Number); const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
      return .2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]); };
    const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
    const opened = async path => { await page.goto(dev.base + '/m/', {waitUntil: 'domcontentloaded'});
      await page.evaluate(() => Object.keys(localStorage).filter(k => k.startsWith('parseh_takebar:')).forEach(k => localStorage.removeItem(k)));
      assert(await open(path), path + ': the take bar is drawn'); await sleep(800); };

    console.log('\n== review 6, 5: "N new on <computer>" means new since the last look, and a phone shows it');
    await opened('/m/books/');
    await sleep(5500);                                   // the shelf looked at
    await page.goto(dev.base + '/m/', {waitUntil: 'domcontentloaded'});
    const n0 = await page.evaluate(() => fetch('/m/holds/api/new').then(r => r.json()).then(j => j.n));
    assert(n0 === 0, 'once the books were looked at, nothing on the computer is new any more: ' + n0);
    for (const [slug, title, code, folder] of [['take-new-one', 'Il libro nuovo arrivato dopo', 'it', 'italian'],
        ['take-long-title', "La straordinaria e lunghissima storia della bicicletta rossa che attraversò tutta l'Italia da Bolzano fino a Lampedusa senza mai fermarsi", 'it', 'italian'],
        ['take-fa-long', 'داستانِ بسیار بلندِ مسافرتِ خانوادگی به شیراز و اصفهان در بهارِ هزار و چهارصد و دو', 'fa', 'persian']])
      sh(`cd ${Dir} && ${PY} tests/app_device.py take-add-book ${Pt} ${slug} '${title.replace(/'/g, "'\\''")}' ${code} ${folder}`);
    assert(await syncNow(), 'three books added on the computer, a sync');
    await opened('/m/books/');
    const nw = await page.evaluate(() => { const b = document.querySelector('[data-tb-new]'); const r = b.getBoundingClientRect();
      return {text: b.hidden ? '' : b.textContent, left: Math.round(r.left), marks: document.querySelectorAll('.tb-item [data-ah-new], .tb-item.app-else[data-ah-new]').length}; });
    assert(nw.text === '3 new on ' + P && nw.marks === 3, 'the chip and the New marks count only the three added since the last look: ' + JSON.stringify(nw));
    assert(nw.left < 390 - 60, 'the "new" chip is in sight on a phone held upright (its left at ' + nw.left + ' px)');
    await shot('review-new');

    console.log('\n== review 16, 7: a long title, and the floating Add');
    await vis('.tb-q').tap();
    await page.keyboard.type('lunghissima', {delay: 20});
    await sleep(700);
    const long = await page.evaluate(() => { const t = document.querySelector('.tb-item:not(.tb-out) .m-btitle'); const lh = parseFloat(getComputedStyle(t).lineHeight);
      return {lines: Math.round(t.getBoundingClientRect().height / lh), again: [...document.querySelectorAll('.tb-item:not(.tb-out) .m-blat')].filter(x => x.offsetParent).length,
              label: t.title}; });
    assert(long.lines <= 3 && long.again === 0 && /fermarsi$/.test(long.label), 'a long title takes three lines at most, said once, the whole of it in its label: ' + JSON.stringify(long));
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await sleep(500);
    const over = await page.evaluate(() => { const a = document.querySelector('.tb-item:not(.tb-out) .ah-fetch').getBoundingClientRect(), f = document.querySelector('.dk-fab').getBoundingClientRect();
      return !(a.right <= f.left || a.left >= f.right || a.bottom <= f.top || a.top >= f.bottom); });
    assert(!over, 'scrolled to the end, the last card\'s Take is out from under the floating Add');
    await shot('review-long');

    console.log('\n== review 12: Persian at the right');
    await page.locator('.tb-q').fill('');
    await vis('.tb-q').tap();
    await page.keyboard.type('شیراز', {delay: 20});
    await sleep(700);
    await page.evaluate(() => window.scrollTo(0, 0));
    const atRight = () => page.evaluate(sel => [...document.querySelectorAll(sel)].filter(t => t.offsetParent && /[؀-ۿ]/.test(t.textContent)).map(t => {
      const r = document.createRange(); r.selectNodeContents(t); const tr = r.getBoundingClientRect(), br = t.getBoundingClientRect();
      return Math.round(br.right - tr.right); }), '.tb-item:not(.tb-out) :is(.m-btitle, .m-blat, h3)');
    const fa1 = await atRight();
    assert(fa1.length && fa1.every(d => d <= 24), 'a Persian title on the books door sits at the right: ' + JSON.stringify(fa1));
    await page.locator('.tb-q').fill('');
    await opened('/studio/');
    await page.locator('select[data-tb-f="lang"]').selectOption('fa');
    await sleep(600);
    const fa2 = await atRight();
    assert(fa2.length >= 2 && fa2.every(d => d <= 24), 'and a Persian document\'s title in the studio, here or on the computer: ' + JSON.stringify(fa2));
    // review 11: the Persian name keeps to itself in the Language filter ("Persian · 14 · فارسی")
    const opt = await page.evaluate(() => [...document.querySelectorAll('select[data-tb-f="lang"] option')].find(o => o.value === 'fa').text);
    assert(opt.includes('⁨فارسی⁩ · '), 'the Persian name is isolated, its count after it: ' + JSON.stringify(opt));
    await shot('review-persian');

    console.log('\n== review 22: the room before and after a Take all, figures that differ');
    dev.setFree(2e6);
    await tap('[data-tb-takeall]');
    const room = await until(() => page.evaluate(() => (document.querySelector('.dk-sheet.dk-in [data-tb-room]') || {}).textContent || ''), 10000);
    const fig = room.match(/^(.+) free on this device · (.+) left after$/);
    assert(fig && fig[1] !== fig[2], 'the room says two different figures: ' + room);
    await shot('review-room');
    dev.setFree(16 * 1024 ** 3);
    await page.keyboard.press('Escape');
    await sleep(400);

    console.log('\n== review 18: the search field');
    // Chromium's own clear button is a blue image; the bar's is a mask painted in its dim ink. What is drawn is read
    // from the field's picture: getComputedStyle cannot read `::-webkit-search-cancel-button` (Chromium 151 answers
    // the input's own style, mask "none", whatever the page's CSS), so the old check was red with the page right
    await page.evaluate(() => { const q = document.querySelector('.tb-q'); q.value = 'x'; q.focus(); });
    await sleep(200);
    const pic = (await page.locator('.tb-q').screenshot()).toString('base64');
    const field = await page.evaluate(async src => {
      const q = document.querySelector('.tb-q');
      const t = document.createElement('i'); t.style.color = getComputedStyle(document.querySelector('.tb-bar')).getPropertyValue('--tb-dim');
      document.body.appendChild(t); const dim = getComputedStyle(t).color.match(/\d+/g).map(Number); t.remove();
      const im = new Image(); im.src = 'data:image/png;base64,' + src; await im.decode();
      const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const x = c.getContext('2d'); x.drawImage(im, 0, 0);
      // the field's end, where the clear button sits (its 'x' typed is at the start)
      const w = Math.min(im.width, Math.round(64 * devicePixelRatio));
      const d = x.getImageData(im.width - w, 0, w, im.height).data; let blue = 0, ink = 0;
      for (let i = 0; i < d.length; i += 4) {
        if (d[i + 2] > d[i] + 40) blue++;
        else if (Math.abs(d[i] - dim[0]) + Math.abs(d[i + 1] - dim[1]) + Math.abs(d[i + 2] - dim[2]) < 60) ink++;
      }
      q.blur();
      return {spell: q.spellcheck, blue, ink, dim: dim.join(',')};
    }, pic);
    assert(field.spell === false && field.blue === 0 && field.ink >= 20, 'no spell-checker under a title; the clear button drawn in the page\'s colour: ' + JSON.stringify(field));

    console.log('\n== review 20: the rows of What this device holds, apart');
    await opened('/m/settings/holds/');
    await page.locator('select[data-tb-f="lang"]').selectOption('it');
    await sleep(600);
    const gaps = await page.evaluate(() => { const rows = [...document.querySelectorAll('.ah-holdlist > .ah-thing:not(.tb-out)')].slice(0, 6);
      return rows.slice(1).map((r, i) => Math.round(r.querySelector('b').getBoundingClientRect().top - rows[i].querySelector('.as-dim').getBoundingClientRect().bottom)); });
    assert(gaps.length >= 3 && gaps.every(g => g >= 12), 'a row\'s last line and the next title stand apart (px): ' + JSON.stringify(gaps));
    const lone = await page.evaluate(() => [...document.querySelectorAll('.ah-holdlist .ah-thing:not(.tb-out) .as-dim')].some(d => {
      const r = document.createRange(); r.selectNodeContents(d); const lines = [...r.getClientRects()]; const last = lines[lines.length - 1];
      return lines.length > 1 && /^\s*·?\s*[\d.]+\s*[KMG]B\s*$/.test(d.textContent.slice(-12)) && last.width < 70; }));
    assert(!lone, 'no size stands alone on a line of its own');
    await shot('review-holds');

    console.log('\n== review 2: the computer cannot be reached');
    dev.partnerAway();
    try {
      await opened('/m/books/');
      const note = await until(() => page.evaluate(() => { const n = document.querySelector('[data-tb-note]'); return n && !n.hidden ? n.textContent : ''; }), 20000);
      assert(note.includes(P + ' cannot be reached'), 'the bar says the computer cannot be reached: ' + note);
      const off = await page.evaluate(() => [...document.querySelectorAll('.tb-item.app-else .ah-fetch')].slice(0, 5).every(b => b.disabled));
      assert(off, 'and its things\' Take wait');
      await shot('review-away');
    } finally { dev.partnerBack(); }
    // back: Try again (unless its own ask every 20 s found it first)
    if (await page.evaluate(() => { const n = document.querySelector('[data-tb-note]'); return !!n && !n.hidden && !!document.querySelector('[data-tb-note-do]'); })) await tap('[data-tb-note-do]');
    assert(await until(() => page.evaluate(() => { const n = document.querySelector('[data-tb-note]'); return !!n && n.hidden; }), 20000), 'back, Try again takes the line away');
    assert(await page.evaluate(() => [...document.querySelectorAll('.tb-item.app-else .ah-fetch')].slice(0, 5).every(b => !b.disabled)), 'and Take is offered again');

    console.log('\n== review 1: dark, chosen in Settings, on the documents and the decks');
    await page.goto(dev.base + '/m/settings/languages/', {waitUntil: 'domcontentloaded'});
    await until(() => page.evaluate(() => !!document.querySelector('[data-theme-set]')), 20000);
    const was = await page.evaluate(() => (document.querySelector('[data-theme-set][aria-checked="true"]') || {}).dataset?.themeSet || 'auto');
    await tap('[data-theme-set="dark"]');
    for (const path of ['/studio/', '/exercises/']) {
      await opened(path);
      const look = await page.evaluate(() => { const g = e => { const c = getComputedStyle(e); return [c.color, c.backgroundColor]; };
        const t = document.querySelector('[data-tb-takeall]');
        return {page: getComputedStyle(document.body).backgroundColor, chip: g(document.querySelector('.tb-chip.tb-where')),
                head: g(document.querySelector('.tb-head')), field: g(document.querySelector('.tb-q')), take: t && !t.hidden ? g(t) : null}; });
      const dark = c => lum(c) < .1;
      assert(dark(look.page) && dark(look.chip[1]) && dark(look.head[1]) && dark(look.field[1]),
             path + ': in dark the bar\'s chips, headings and field are dark with the page: ' + JSON.stringify(look));
      assert([look.chip, look.head, look.field].concat(look.take ? [look.take] : []).every(x => contrast(x[0], x[1]) >= 4.5),
             path + ': every text of the bar reads at 4.5 : 1 or more');
      await shot('review-dark-' + path.replace(/\//g, ''));
    }
    await page.goto(dev.base + '/m/settings/languages/', {waitUntil: 'domcontentloaded'});
    await until(() => page.evaluate(() => !!document.querySelector('[data-theme-set]')), 20000);
    await tap('[data-theme-set="' + was + '"]');
  }
} catch (e) {
  fails.push('crashed: ' + (e.stack || e));
  console.log(e.stack || e);
} finally {
  await dev.close();
}
console.log('\n' + passed + ' passed, ' + fails.length + ' failed');
if (fails.length) { fails.forEach(f => console.log('  - ' + f)); Deno.exit(1); }
