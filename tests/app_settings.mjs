// SPDX-License-Identifier: GPL-3.0-or-later
/* SETTINGS IN THE APP, THE HUB'S DOOR AND THE SHELVES' ADD (a0.7.1, lane 3A; docs/app-ui.md "The hub and the
   shelves" and "Settings (3A)"), driven through the launcher's harness (tests/lib/applaunch.mjs), headless, with the
   seeded tree, the device's limits on and a computer beside it as the partner, BY TOUCH, in the five forms:

     * the hub draws the Settings door (first of the lower doors, the backup reminder in amber on it) and a tap on it
       opens /m/settings/; each shelf has its Add, floating low at the right on a phone, beside the title on a
       tablet, leading to lane 3B's address; on a tablet sideways the books' language groups sit side by side;
     * every tap area at least 48 px and no sideways scroll, on the list and in every section, in every form;
       back from a section returns to the list where the two are not side by side (a phone, a 600 px split);
     * the keyboard up in the "Type its code" sheet leaves the form as it was and the field in view;
     * PAIRING BY A PASTED PAYLOAD REALLY PAIRS: the partner's own payload pasted, the question answered, and the
       device's server then lists the partner;
     * a document changed on the device and on the computer is settled by sync, never asked: one line under Settled
       by sync, at phone and tablet width;
     * A BACKUP OUT THEN IN ROUND-TRIPS: "Save…" on Everything goes through ParsehApp.saveUrl (never as bytes
       through the page) into downloads/; a document is deleted; the zip is picked (ParsehApp.pickFile), the sheet
       says what it holds, Load, the server's task ends, and the document is back;
     * Reading help says a download's size before, and REFUSES one that will not fit (ParsehApp.freeSpace small):
       no Get button, and nothing asked of the server; with room, Get asks for it;
     * Your prompts: Share hands the prompt's file to ParsehApp.share; Delete asks first; "Bring one in" through
       ParsehApp.pickFile brings it back;
   and last the suite's own proof: the bridge without freeSpace, and the kit's back that does not return to the
   list, each make a check above fail.  SHOTS=<dir> writes every section in the five forms, with an index.html.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_settings.mjs */
import { startDevice, FORMS } from './lib/applaunch.mjs';
import { until, onPage, still, watch, check, checks, counts, done } from './lib/check.mjs';

const FIVE = ['phone', 'phone-sideways', 'tablet', 'tablet-sideways', 'split'];
const SECTIONS = ['devices', 'jobs', 'holds', 'backups', 'reading', 'languages', 'prompts', 'about'];
const SHOTS = Deno.env.get('SHOTS') || '';
// THE SUITE'S SOFT CHECK, its name first as it always was, answering whether it held: the toolbox's check (a failure
// counted, the suite goes on).  While the suite's own proof runs its checks against broken files (brokenRuns), they
// are recorded in the proof's own set instead -- whose failures are the ones wanted -- never in the suite's
let proof = null;
const expect = (name, ok, detail = '') => {
  (proof ? proof.check : check)(!!ok, name, detail && !ok ? String(detail).slice(0, 400) : undefined);
  return !!ok;
};
const HOME = Deno.env.get('HOME');
const dev = await startDevice({form: 'phone', partner: true, headless: true,
                               run: HOME + '/.cache/parseh-tests-tmp/a071-3a/settings-run', keep: !!Deno.env.get('KEEP')});
const shots = [];
async function shot(name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  const file = `${name}--${dev.form}.png`;
  await dev.page.screenshot({path: SHOTS + '/' + file, fullPage: !['tablet-sideways'].includes(dev.form)});
  await dev.touchOn(dev.page);
  shots.push({name, form: dev.form, file});
}

/* ---------------- touch ---------------- */
async function rect(p, sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, sel);
}
// two frames: what a change of the page's set going (a class, a transition) has started by then
const frames = p => p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
// THE KIT AT REST: no sheet, scrim, dialog or bar of the kit's in the middle of a slide or a fade (getAnimations: the
// CSS transitions and animations; one that repeats for ever, a spinner, is no slide)
const KIT = '.dk-sheet, .dk-scrim, .dk-dialog, .dk-actionbar, [data-pane]';
async function calm(p, what) {
  await frames(p);
  await onPage(p, sel => !document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.getTiming().iterations !== Infinity &&
    a.effect.target && a.effect.target.closest && a.effect.target.closest(sel)), KIT, (what || 'the page') + ': the kit at rest', {ms: 10000});
}
async function tap(p, sel) {
  await p.evaluate(s => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center', inline: 'nearest'}); }, sel);
  // the target where it stays: scrolled to, its sheet in
  await calm(p, 'before a tap on ' + sel);
  const r = await still(() => rect(p, sel), sel + ' standing', {quiet: 100, ms: 10000});
  if (!r || !r.w) throw Error('nothing to tap: ' + sel);
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  // what the tap set going ended (a sheet in or out); what it leads to is waited for at each call
  await calm(p, 'a tap on ' + sel);
}
async function tapText(p, scope, text) {
  // the button there, in a sheet that has finished sliding in
  await calm(p, 'the sheet before “' + text + '”');
  const sel = await until(() => p.evaluate(([scope, text]) => {
    const b = [...document.querySelectorAll(scope + ' button, ' + scope + ' a')].find(e => e.textContent.trim().startsWith(text) && e.getClientRects().length);
    if (!b) return null;
    b.setAttribute('data-t-tap', '1');
    return '[data-t-tap]';
  }, [scope, text]), 'a button “' + text + '” in ' + scope, {ms: 10000});
  await tap(p, sel);
  await p.evaluate(() => document.querySelectorAll('[data-t-tap]').forEach(e => e.removeAttribute('data-t-tap'))).catch(() => {});
}
// a predicate run in the page, waited for: the toolbox's (it throws on its timeout, saying what it last saw)
const waitFor = (p, fn, arg, ms = 15000, what = '') => onPage(p, fn, arg, what || String(fn).replace(/\s+/g, ' ').slice(0, 100), {ms}).then(() => true);
// what a section shows, drawn: its body's content and height standing (its cards come as their answers do)
const drawnNow = (p, id) => p.evaluate(id => { const b = document.querySelector('#as-' + id + ' .as-body');
  return b ? [b.innerHTML.length, Math.round(b.getBoundingClientRect().height)] : null; }, id);
const drawn = (p, id) => still(() => drawnNow(p, id), 'the section ' + id + ' drawn', {quiet: 400, ms: 30000});
// a draft as the server holds it (lib/devkit.js draft(): written 600 ms after the last change)
const draftOf = async key => JSON.stringify((await api('/__drafts/' + encodeURIComponent(key))).body || {});
const sheetSel = '.dk-sheet.dk-in';
// back: the sheet open closed (one step of the back order), and the kit at rest after it
async function backTo(p) {
  const w = await watch(() => p.evaluate(() => [document.querySelectorAll('.dk-sheet.dk-in, .dk-dialog.dk-in').length, location.href]), 'what back closes');
  await dev.back();
  await w.changed({ms: 10000});
  await calm(p, 'back');
}

/* ---------------- what a page is measured by ---------------- */
const SMALL = `(() => {
  const sel = 'a[href],button,input,select,textarea,summary,[role=button],[tabindex]:not([tabindex="-1"])';
  const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const cs = getComputedStyle(el);
    if (!el.getClientRects().length || cs.visibility === 'hidden') continue;
    if (el.closest('[data-pane]') && el.closest('[data-pane]').offsetParent === null) continue;
    if (el.tagName === 'A' && el.parentElement.closest('p,li') &&
        el.parentElement.textContent.trim().length > el.textContent.trim().length + 20) continue;   // running text
    if (el.tagName === 'INPUT' && (el.type === 'radio' || el.type === 'checkbox') && el.closest('label')) {
      const b = el.closest('label').getBoundingClientRect();
      if (b.width >= 47.5 && b.height >= 47.5) continue;                                          // its label is the target
    }
    const box = el.getBoundingClientRect();
    if (box.width < 47.5 || box.height < 47.5)
      out.push((el.getAttribute('data-go') || el.className || el.tagName) + ' "' + el.textContent.trim().slice(0, 24) + '" ' +
               Math.round(box.width) + 'x' + Math.round(box.height));
  }
  return out;
})()`;
const SIDEWAYS = '(() => Math.round(document.scrollingElement.scrollWidth - innerWidth))()';
async function api(path, body) {
  const r = await fetch(dev.base + path, body === undefined ? {headers: {Cookie: 'parseh_app_key=' + dev.key}} :
    {method: 'POST', body: JSON.stringify(body), headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text();
  try { return {status: r.status, body: JSON.parse(t)}; } catch (_) { return {status: r.status, body: t}; }
}
async function aboutVersions() {
  for (const [version, short, detail] of [
    ['launcher', 'in a test window', 'In a test window that stands in for the Android app (the launcher)'],
    ['a0.7.1 (1)', 'the Android app a0.7.1 (1)', 'a0.7.1 (1)'],
    ['', 'in this browser', 'In this browser']
  ]) {
    const ctx = await dev.newContext('phone');
    const page = await ctx.newPage();
    try {
      await page.addInitScript(v => {
        let shell;
        function install(value) { shell = v ? {...value, version: () => v} : undefined; }
        install(window.ParsehApp);
        Object.defineProperty(window, 'ParsehApp', {configurable: true, get: () => shell, set: install});
      }, version);
      await page.goto(dev.base + '/m/settings/');
      const row = page.locator('[data-said=about]');
      await page.waitForFunction(() => (document.querySelector('[data-said=about]')?.textContent || '').includes(' · '));
      const line = await row.innerText();
      await page.locator('[data-go=about]').tap();
      const fact = page.locator('#as-about [data-appver]');
      await fact.waitFor({state: 'visible'});
      const long = await fact.innerText();
      expect('Settings list and About identify ' + (version || 'a browser'), line.endsWith(short) && long === detail,
            JSON.stringify({line, long}));
    } finally { await ctx.close(); }
  }
}
async function openSection(id) {
  await dev.open('/m/settings/' + id + '/');
  await waitFor(dev.page, id => { const s = document.querySelector('#as-' + id + '.as-open .as-body');
    return s && s.children.length > 0; }, id);
  await drawn(dev.page, id);
  await calm(dev.page, 'the section ' + id);
}

/* ================================================================ the hub, the shelves */
async function hubAndShelves() {
  await dev.turn('phone');
  // Hold the reminder's separate response. The doors and ordinary counts
  // must be usable even while the startup inventory is still deciding it.
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  const summary = '**/m/settings/api/summary';
  const hold = async route => { await gate; await route.continue(); };
  await dev.page.route(summary, hold);
  await dev.open('/');
  await dev.page.locator('.hub-mobile [data-count-kind="books"]').waitFor();
  await dev.page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
  const boxes = () => dev.page.locator('.hub-mobile .m-door').evaluateAll(nodes => nodes.map(el => {
    const box = el.getBoundingClientRect();
    return [box.x, box.y, box.width, box.height];
  }));
  const before = await boxes();
  release();
  await dev.page.unroute(summary, hold);
  await waitFor(dev.page, () => {
    const badge = document.querySelector('.app-settings-door [data-settings-backup]');
    return badge && badge.textContent === 'No backup yet of what you made here' && !badge.hasAttribute('data-settings-backup-pending');
  });
  const hub = await dev.page.evaluate(() => {
    const more = document.querySelector('.hub-mobile .m-more-doors');
    const d = document.querySelector('a.app-settings-door');
    const warning = d && d.querySelector('.tag.app-warn[data-settings-backup]');
    return {first: more && more.firstElementChild === d, href: d && d.getAttribute('href'),
            warn: warning && warning.textContent, border: warning && getComputedStyle(warning).borderTopColor,
            visible: !!(d && d.getClientRects().length)};
  });
  expect('the hub: the Settings door is the first of the lower doors', hub.first && hub.visible && hub.href === '/m/settings/', JSON.stringify(hub));
  expect('the hub: the backup reminder (decision 5) is on the door, in amber',
        hub.warn === 'No backup yet of what you made here' && hub.border === 'rgb(183, 121, 31)', JSON.stringify(hub));
  const after = await boxes();
  expect('the hub: every door keeps its place and size when the backup reminder arrives',
        JSON.stringify(before) === JSON.stringify(after), JSON.stringify({before, after}));
  await shot('hub');
  await tap(dev.page, 'a.app-settings-door');
  await waitFor(dev.page, () => location.pathname === '/m/settings/' && document.querySelector('.as-row'));
  expect('the hub: a tap on the door opens Settings', new URL(dev.page.url()).pathname === '/m/settings/', dev.page.url());

  const want = {'/m/books/': '/m/books/add/', '/m/videos/': '/m/videos/add/', '/studio/': '/m/docs/add/', '/exercises/': '/m/decks/add/'};
  for (const form of ['phone', 'tablet']) {
    await dev.turn(form);
    for (const [shelf, to] of Object.entries(want)) {
      await dev.open(shelf);
      await waitFor(dev.page, () => document.querySelector('[data-app-add]'));
      // the head and its Add where they stay
      await still(() => dev.page.evaluate(() => [...document.querySelectorAll('.app-add-fab, .app-add-side, .dk-shelfhead')]
        .map(e => JSON.stringify(e.getBoundingClientRect()))), shelf + ': the shelf head standing', {quiet: 300, ms: 10000});
      const m = await dev.page.evaluate(() => {
        const vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
        const fab = document.querySelector('.app-add-fab'), side = document.querySelector('.app-add-side');
        const r = fab && vis(fab) ? fab.getBoundingClientRect() : null;
        return {fab: vis(fab), side: vis(side), href: (vis(fab) ? fab : side || {}).getAttribute?.('href'),
                low: r ? r.bottom > innerHeight * 0.85 && r.right > innerWidth * 0.6 : null, h: r ? r.height : null,
                w: innerWidth, sideways: Math.round(document.scrollingElement.scrollWidth - innerWidth)};
      });
      if (form === 'phone')
        expect(`${form} ${shelf}: "+ Add" floats low at the right, 56 px, to ${to}`, m.fab && !m.side && m.low && m.h >= 55 && m.href === to, JSON.stringify(m));
      else
        expect(`${form} ${shelf}: Add beside the title, no floating button, to ${to}`, m.side && !m.fab && m.href === to, JSON.stringify(m));
      expect(`${form} ${shelf}: no sideways scroll`, m.sideways <= 1, JSON.stringify(m));
      /* review lane F2 (D3): ONE SHELF HEAD from the kit: the title drawn alike on every shelf, Add with the same
         words ("+ Add" floating on a phone, named "Add a book"; "+ Add a book" beside the title on a tablet), the
         chips in one row that scrolls sideways, each 48 px */
      const hd = await dev.page.evaluate(() => {
        const vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
        const h = document.querySelector('.dk-shelfhead'), t = h && h.querySelector('.dk-shelfhead-title');
        const cs = t && getComputedStyle(t), row = h && h.querySelector('.dk-chips');
        const chips = row ? [...row.querySelectorAll('.chip')] : [];
        const tops = new Set(chips.map(c => Math.round(c.getBoundingClientRect().top)));
        const fab = document.querySelector('.dk-fab'), side = h && h.querySelector('.dk-shelfhead-add');
        return {head: !!h, title: t ? t.textContent.trim() : '', tag: t && t.tagName, face: cs ? cs.fontFamily.split(',')[0] + ' ' + cs.fontWeight + ' ' + cs.fontSize : '',
                chips: chips.length, chipMin: chips.length ? Math.min(...chips.map(c => c.getBoundingClientRect().height)) : 0,
                oneRow: tops.size <= 1, scrolls: row ? getComputedStyle(row).overflowX : '', wrap: row ? getComputedStyle(row).flexWrap : '',
                fab: vis(fab) ? fab.textContent.trim() : null, fabName: fab ? fab.getAttribute('aria-label') : '',
                side: vis(side) ? side.textContent.trim() : null, sideInRow: !!(side && side.parentNode === t.parentNode)};
      });
      const what = {'/m/books/': 'a book', '/m/videos/': 'a video', '/studio/': 'a document', '/exercises/': 'a deck'}[shelf];
      const title = {'/m/books/': 'Books', '/m/videos/': 'Videos', '/studio/': 'Documents', '/exercises/': 'Exercises'}[shelf];
      expect(`${form} ${shelf}: the kit's shelf head, its title "${title}" an h1`, hd.head && hd.title === title && hd.tag === 'H1', JSON.stringify(hd));
      (globalThis.__faces = globalThis.__faces || {})[form + shelf] = hd.face;
      expect(`${form} ${shelf}: the chips in one row that scrolls sideways, each 48 px`,
            hd.chips >= 2 && hd.oneRow && hd.scrolls === 'auto' && hd.wrap === 'nowrap' && hd.chipMin >= 47.5, JSON.stringify(hd));
      if (form === 'phone')
        expect(`${form} ${shelf}: the floating door says "+ Add", named "Add ${what}"`, hd.fab === '+ Add' && hd.fabName === 'Add ' + what && hd.side === null, JSON.stringify(hd));
      else
        expect(`${form} ${shelf}: "+ Add ${what}" beside the title, no floating door`, hd.side === '+ Add ' + what && hd.sideInRow && hd.fab === null, JSON.stringify(hd));
      // review mend T4: one h1 that says the shelf's title (the library's was drawn twice on a tablet)
      const h1s = await dev.page.evaluate(t => [...document.querySelectorAll('main h1')].filter(h => h.getClientRects().length && h.textContent.trim() === t).length, title);
      expect(`${form} ${shelf}: T4 one h1 "${title}"`, h1s === 1, String(h1s));
      if (shelf === '/m/books/') await shot('books');
    }
    const faces = new Set(Object.entries(globalThis.__faces).filter(([k]) => k.startsWith(form + '/')).map(([, v]) => v));
    expect(`${form}: the four shelves' titles in one face and size`, faces.size === 1, JSON.stringify(globalThis.__faces));
  }
  /* review lane F2 (D4): the studio's library: its search behind 🔍 (the field, a 48-px switch, the order), and
     each card ONE date, said as words */
  for (const form of ['phone', 'tablet-sideways']) {
    await dev.turn(form);
    await dev.open('/studio/');
    await waitFor(dev.page, () => document.querySelector('#app-libfind') && document.querySelector('#cards .card'));
    await still(() => dev.page.evaluate(() => [document.querySelectorAll('#cards .card').length, Math.round(document.querySelector('#cards').getBoundingClientRect().top)]),
                form + ' /studio/: the library drawn', {quiet: 300, ms: 10000});
    const lib = await dev.page.evaluate(() => {
      const vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
      const dates = [...document.querySelectorAll('#cards .card .dates')].map(d => d.textContent.trim());
      return {field: vis(document.querySelector('#search')), switchOn: vis(document.querySelector('#intext')),
              sort: vis(document.querySelector('#sort')), first: (document.querySelector('main').innerText || '').split('\n')[0],
              dates, top: Math.round(document.querySelector('#cards').getBoundingClientRect().top)};
    });
    expect(`${form} /studio/: no search rows before the list until 🔍 (field, switch and order hidden)`,
          !lib.field && !lib.switchOn && !lib.sort, JSON.stringify(lib));
    expect(`${form} /studio/: each card says one date, in words ("changed 3 h ago")`,
          lib.dates.length > 0 && lib.dates.every(d => /^changed (just now|\d+ min ago|\d+ h ago|yesterday|\d+ days ago|on .+)$/.test(d)),
          JSON.stringify(lib.dates));
    await tap(dev.page, '#app-libfind');
    await waitFor(dev.page, () => document.querySelector('#app-libfind').getAttribute('aria-expanded') === 'true', null, 5000, '🔍 opened');
    await still(() => dev.page.evaluate(() => [...document.querySelectorAll('#search, #intext, #sort')].map(e => JSON.stringify(e.getBoundingClientRect()))),
                form + ' /studio/: the search rows standing', {quiet: 300, ms: 10000});
    const open = await dev.page.evaluate(() => {
      const r = s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const b = e.getBoundingClientRect(); return {h: Math.round(b.height), top: Math.round(b.top)}; };
      const sw = document.querySelector('#intext');
      return {expanded: document.querySelector('#app-libfind').getAttribute('aria-expanded'), field: r('#search'),
              label: r('label.app-libswitch'), sw: r('#intext'), role: sw && sw.getAttribute('role'), sort: r('#sort'),
              focused: document.activeElement && document.activeElement.id, inHead: !!document.querySelector('.dk-shelfhead #search')};
    });
    expect(`${form} /studio/: 🔍 opens the field in the head, "Search in the text too" a 48-px switch, then the order`,
          open.expanded === 'true' && open.inHead && open.field && open.label && open.label.h >= 47.5 && open.sw && open.sw.h >= 47.5 &&
          open.role === 'switch' && open.sort && open.sort.h >= 47.5 && open.field.top < open.label.top && open.label.top < open.sort.top,
          JSON.stringify(open));
    expect(`${form} /studio/: the field takes the focus`, open.focused === 'search', JSON.stringify(open));
    const titles = () => dev.page.evaluate(() => [...document.querySelectorAll('#cards .card h3')].map(h => h.textContent.trim()));
    let w = await watch(titles, 'the library’s cards');
    await dev.page.keyboard.type('phone');
    // the page's own search drawn: the cards changed, then standing
    await w.changed({ms: 15000});
    const found = await still(titles, form + ' /studio/: the cards found', {quiet: 300, ms: 15000});
    expect(`${form} /studio/: the moved field still searches (the page's own handler)`, found.length >= 1 && found.every(t => /phone/i.test(t)), JSON.stringify(found));
    w = await watch(titles, 'the library’s cards');
    await dev.page.fill('#search', '');
    await w.changed({ms: 15000});
  }
  await dev.turn('tablet-sideways');
  await dev.open('/m/books/');
  await still(() => dev.page.evaluate(() => [...document.querySelectorAll('.app-group')].filter(g => !g.hidden).map(g => Math.round(g.getBoundingClientRect().top))),
              'tablet sideways /m/books/: the language groups standing', {quiet: 400, ms: 15000});
  const rows = await dev.page.evaluate(() => {
    const tops = new Set([...document.querySelectorAll('.app-group')].filter(g => !g.hidden).map(g => Math.round(g.getBoundingClientRect().top)));
    return {groups: document.querySelectorAll('.app-group').length, rows: tops.size};
  });
  expect('tablet sideways /m/books/: the language groups sit side by side as blocks', rows.groups > 3 && rows.rows < rows.groups, JSON.stringify(rows));
  await shot('books');
}

/* ================================================================ pairing by a pasted payload */
async function pairing() {
  await dev.turn('phone');
  await openSection('devices');
  const before = (await api('/settings/api/devices/state', {})).body.partners.length;
  const offer = await dev.partnerPost('/settings/api/devices/pair-start');
  // what the computer shows names its own addresses; in this test the computer listens on 127.0.0.1 only, so that
  // address goes first, as the person's computer's reachable one would be (the page tries each in turn)
  const payload = offer.body.qr.replace(/&at=/, '&at=127.0.0.1:' + dev.partnerPort + ',');
  await tap(dev.page, '[data-paste]');
  await dev.page.waitForSelector(sheetSel + ' input', {timeout: 5000});
  await shot('settings-devices-paste');
  await dev.page.fill(sheetSel + ' input', payload);
  await tapText(dev.page, sheetSel, 'Next');
  await waitFor(dev.page, () => /Pair with the Parseh at/.test((document.querySelector('.dk-sheet.dk-in') || {}).textContent || ''));
  // a0.7.3 P4: the page tells the shell that notifications start to matter, with the sentence that says why
  await dev.page.evaluate(() => { window.__wants = [];
    window.addEventListener('parseh:wants-notifications', e => window.__wants.push(e.detail)); });
  await tapText(dev.page, sheetSel, 'Pair');
  const paired = await waitFor(dev.page, () => /Paired with/.test(document.querySelector('#as-devices .as-said').textContent) &&
                                              document.querySelector('[data-partner]'), null, 40000);
  const after = (await api('/settings/api/devices/state', {})).body.partners;
  const wants = await dev.page.evaluate(() => window.__wants);
  expect('pairing tells the shell that notifications start to matter (parseh:wants-notifications, with its reason)',
        // the first sync may tell it first (lib/syncprogress.js, reason 'sync'): its record can come before the pairing's
        // answer does, so the pairing's own word is looked for among them, not at their head
        (w => w && /notification/.test(w.text) && w.why === w.text)(wants.find(w => w.reason === 'pairing')),
        JSON.stringify(wants.map(w => w.reason)));
  expect('pairing by a pasted payload really pairs: the partner is listed by the server and drawn',
        paired && before === 0 && after.length === 1,
        JSON.stringify({before, after: after.length, said: await dev.page.evaluate(() => document.querySelector('#as-devices .as-said').textContent)}));
  // the device's name comes from the app (PARSEH_APP_NAME, which the launcher gives), never the host's "localhost"
  const me = (await api('/settings/api/devices/state', {})).body;
  const seen = ((await dev.partnerPost('/settings/api/devices/state')).body.partners || []).map(p => p.name);
  expect('the device is named by the app ("Launcher phone"), here and on the computer it paired with',
        (me.this || {}).name === 'Launcher phone' && seen.includes('Launcher phone'),
        JSON.stringify({me: (me.this || {}).name, seen}));
  // the section is redrawn as the first sync after pairing goes on (its overview waits for the exchange while the
  // seeded shelf is sent): wait for it rather than catch it half drawn
  const bg = await waitFor(dev.page, () => !!document.querySelector('[data-background] input[value="hourly-wifi"]'), null, 90000);
  expect('Syncing in the background is drawn once a computer is paired (the bridge offers it)', bg,
        await dev.page.evaluate(() => (document.querySelector('#as-devices .as-said') || {}).textContent + ' | partners drawn: ' +
                                      document.querySelectorAll('[data-partner]').length));
}

/* ================================================================ changed on both: settled by sync, said in a line (a0.8.0) */
async function questions() {
  const doc = dev.seeded.docs[0].id;
  // a launcher's documents live beside root/: library/<folder>/<id>/source.md
  const exists = f => { try { Deno.statSync(f); return true; } catch (_) { return false; } };
  const folderOf = tree => { for (const e of Deno.readDirSync(tree + '/library')) if (e.isDirectory && exists(tree + '/library/' + e.name + '/' + doc)) return e.name; return ''; };
  const Dv = dev.run + '/device/library/' + folderOf(dev.run + '/device') + '/' + doc + '/source.md';
  const P = dev.run + '/partner/library/' + folderOf(dev.run + '/device') + '/' + doc + '/source.md';
  await api('/settings/api/devices/sync-now', {});
  expect('the document reached the computer by the first sync', await until(() => exists(P), 'the document on the computer', {ms: 60000, every: 700}).catch(() => false), P);
  const text = await Deno.readTextFile(Dv);
  const lines = text.split('\n'), at = lines.findIndex((l, i) => i > 4 && l.trim() && !l.startsWith('#') && !l.startsWith('---'));
  const edit = (t, word) => { const ls = t.split('\n'); ls[at] = ls[at] + ' ' + word; return ls.join('\n'); };
  await Deno.writeTextFile(Dv, edit(text, 'edited on the phone'));
  await Deno.writeTextFile(P, edit(await Deno.readTextFile(P), 'edited on the computer'));
  // synced until the overview says it was settled: a sync asked before the device has logged its own change on its
  // disk (lib/synclog.py, DEBOUNCE after the last touch) settles nothing, so it is asked again every 5 s
  let asked = 0;
  const ov = await until(async () => {
    if (Date.now() - asked > 5000) { asked = Date.now(); await api('/settings/api/devices/sync-now', {}); }
    const b = (await api('/settings/api/devices/overview', {})).body;
    return (b.settled || []).length ? b : null; }, 'a change settled by sync', {ms: 60000, every: 700});
  expect('nothing is asked: the overview has no questions', ov && !('questions' in ov), JSON.stringify(Object.keys(ov || {})));
  expect('the same line edited on both sides is settled by sync, in one line', ov && ov.settled.length === 1 && ov.settled[0].what === 'newer',
        JSON.stringify((ov || {}).settled || []).slice(0, 300));
  await api('/settings/api/devices/sync-now', {});
  expect('and both sides hold the same version', await until(async () => (await Deno.readTextFile(Dv)) === (await Deno.readTextFile(P)), 'both sides the same version', {ms: 30000, every: 700}));
  if (!ov) return;
  for (const form of ['phone', 'tablet']) {
    await dev.turn(form);
    await openSection('devices');
    const got = await waitFor(dev.page, () => !!document.querySelector('#as-devices [data-settled-card] li[data-settled]'), null, 8000, 'the settled line') &&
      await dev.page.evaluate(() => ({text: document.querySelector('#as-devices [data-settled-card] li[data-settled]').textContent,
                                      sideways: Math.round(document.scrollingElement.scrollWidth - innerWidth)}));
    expect(`${form}: Settled by sync says what happened in one line`, got && /changed here and on .*(newer)/.test(got.text), JSON.stringify(got));
    expect(`${form}: no sideways scroll`, got && got.sideways <= 1, JSON.stringify(got));
    await shot('settings-devices-settled');
    await backTo(dev.page);
  }
  await dev.turn('phone');
}

/* ================================================================ the typed code's draft survives a reload and a restart */
async function pairDraft() {
  await dev.turn('phone');
  const open = async () => {
    await openSection('devices');
    // the section's cards above the pairing card (the computers, Syncing in the background) are drawn when the
    // overview comes back, which after the server was killed and started again can take longer than openSection's
    // pause: the tap waits until the button has stopped moving (seen once, a0.7.5 P4: it met the radio that took
    // its place)
    const at = () => dev.page.evaluate(() => { const b = document.querySelector('[data-type]').getBoundingClientRect();
      return {y: Math.round(b.top), h: Math.round(b.height)}; });
    // paired by now: the overview has come back once "Syncing in the background" is drawn
    await dev.page.waitForSelector('[data-bg] [data-background]', {timeout: 20000});
    const before = await still(at, 'Type its code standing', {quiet: 250, ms: 15000});
    // the draft is asked of the server as the sheet opens (lib/devkit.js draft(): its GET), and put into the fields
    const asked = dev.page.waitForResponse(r => r.request().method() === 'GET' && decodeURIComponent(r.url()).endsWith('/__drafts/settings:pair-typed'), {timeout: 15000});
    await tap(dev.page, '[data-type]');
    try { await dev.page.waitForSelector(sheetSel + ' [data-code]', {timeout: 5000}); }
    catch (e) {
      // the sheet opens on the click itself: when it is not there, say where the button was and what the tap met
      console.log('  the pairing sheet did not open:', JSON.stringify({before, page: await dev.page.evaluate(([y, h]) => {
        const b = document.querySelector('[data-type]'), r = b && b.getBoundingClientRect(), hit = document.elementFromPoint(innerWidth / 2, y + h / 2);
        return {url: location.href, ready: document.readyState, now: r && Math.round(r.top), sheets: document.querySelectorAll('.dk-sheet').length,
                scrims: [...document.querySelectorAll('.dk-scrim')].map(n => n.className), hit: hit && (hit.outerHTML || '').slice(0, 160)};
      }, [before.y, before.h])}));
      throw e;
    }
    await asked; await frames(dev.page);
  };
  const read = () => dev.page.evaluate(() => { const s = document.querySelector('.dk-sheet.dk-in');
    return {code: s.querySelector('[data-code]').value, address: s.querySelector('[data-address]').value, fp: s.querySelector('[data-fp]').value}; });
  const typed = {code: 'K7QM2X', address: '192.168.1.40:7654', fp: 'ab12'};
  await open();
  await dev.page.fill(sheetSel + ' [data-code]', typed.code);
  await dev.page.fill(sheetSel + ' [data-address]', typed.address);
  await dev.page.fill(sheetSel + ' [data-fp]', typed.fp);
  // the kit sends a draft 600 ms after the last key: on the server, as typed
  await until(async () => (await draftOf('settings:pair-typed')).includes(typed.fp) && (await draftOf('settings:pair-typed')).includes(typed.code),
              'the typed code as a draft on the server', {ms: 15000});
  await dev.page.reload();
  await open();
  const r1 = await read();
  expect('the typed code, address and fingerprint come back after a reload', JSON.stringify(r1) === JSON.stringify(typed), JSON.stringify(r1));
  await dev.killBySystem();
  await open();
  const r2 = await read();
  expect('and after the server is killed and started again (stopped by the system)', JSON.stringify(r2) === JSON.stringify(typed), JSON.stringify(r2));
  await tapText(dev.page, sheetSel, 'Cancel');
  await waitFor(dev.page, () => !document.querySelector('.dk-sheet.dk-in'), null, 8000, 'the sheet closed');
}

/* ================================================================ every form */
async function forms(broken = false) {
  for (const form of FIVE) {
    await dev.turn(form);
    await dev.open('/m/settings/');
    await waitFor(dev.page, () => window.__appSettings && window.__appSettings.ready);
    // the list drawn: its rows and what each says standing
    await still(() => dev.page.evaluate(() => [...document.querySelectorAll('.as-row')].map(e => e.textContent.length + ':' + Math.round(e.getBoundingClientRect().top))),
                form + ': the list drawn', {quiet: 400, ms: 15000});
    await calm(dev.page, form + ': the list');
    const two = await dev.page.evaluate(() => document.querySelector('#as-panes').classList.contains('dk-two'));
    const expectTwo = form === 'tablet' || form === 'tablet-sideways';
    if (!broken) {
      expect(`${form}: the list beside the section only on a tablet (720 px and more)`, two === expectTwo, String(two));
      const small = await dev.page.evaluate(SMALL);
      expect(`${form}: every tap area on the list at least 48 px`, small.length === 0, small.join(', '));
      expect(`${form}: no sideways scroll on the list`, (await dev.page.evaluate(SIDEWAYS)) <= 1);
      await shot('settings');
    }
    for (const id of broken ? ['backups'] : SECTIONS) {
      if (two) await openSection(id);
      else {
        await dev.open('/m/settings/');
        await waitFor(dev.page, () => window.__appSettings && window.__appSettings.ready);
        await tap(dev.page, `.as-row[data-go="${id}"]`);
        await waitFor(dev.page, id => { const s = document.querySelector('#as-' + id + '.as-open .as-body');
          return s && s.children.length > 0; }, id);
        await drawn(dev.page, id);
        await calm(dev.page, 'the section ' + id);
      }
      if (!broken) {
        const small = await dev.page.evaluate(SMALL);
        expect(`${form} ${id}: every tap area at least 48 px`, small.length === 0, small.join(', '));
        expect(`${form} ${id}: no sideways scroll`, (await dev.page.evaluate(SIDEWAYS)) <= 1, String(await dev.page.evaluate(SIDEWAYS)));
        await shot('settings-' + id);
      }
      if (!two) {
        const res = await dev.back();
        // what back left: read once the panes stand (a kit whose back does not return leaves them as they were)
        await calm(dev.page, 'back from ' + id);
        const st = await still(() => dev.page.evaluate(() => ({list: !!document.querySelector('[data-pane=a]').offsetParent,
          sec: !!document.querySelector('[data-pane=b]').offsetParent, path: location.pathname})), form + ' ' + id + ': the panes after back', {quiet: 300, ms: 10000});
        const ok = expect(`${broken ? 'BROKEN ' : ''}${form} ${id}: back returns from the section to the list`,
                         st.list && !st.sec && st.path === '/m/settings/', JSON.stringify(st) + ' ' + res);
        if (broken) return ok;
      }
    }
  }
}

/* ================================================================ the keyboard */
async function keyboard() {
  for (const form of ['phone', 'phone-sideways', 'tablet-sideways']) {
    await dev.turn(form);
    await openSection('devices');
    await tap(dev.page, '[data-type]');
    await dev.page.waitForSelector(sheetSel + ' [data-code]', {timeout: 5000});
    await tap(dev.page, sheetSel + ' [data-code]');
    const before = await dev.page.evaluate(() => document.documentElement.getAttribute('data-form'));
    await dev.keyboard(true);
    // the kit hears the keyboard (html[data-keyboard=up]) and keeps the field in view: read once it stands
    await waitFor(dev.page, () => document.documentElement.getAttribute('data-keyboard') === 'up', null, 10000, 'the keyboard heard');
    await still(() => dev.page.evaluate(() => { const r = document.querySelector('.dk-sheet.dk-in [data-code]').getBoundingClientRect();
      return [Math.round(r.top), Math.round(r.bottom), Math.round(visualViewport.height)]; }), form + ': the field placed', {quiet: 300, ms: 10000});
    const m = await dev.page.evaluate(() => {
      const f = document.querySelector('.dk-sheet.dk-in [data-code]'), r = f.getBoundingClientRect(), vv = visualViewport;
      return {form: document.documentElement.getAttribute('data-form'), kb: document.documentElement.getAttribute('data-keyboard'),
              focus: document.activeElement === f, top: r.top, bottom: r.bottom, edge: vv.offsetTop + vv.height};
    });
    expect(`${form}: the keyboard up in "Type its code" leaves the form ${before}, the field in view`,
          m.form === before && m.kb === 'up' && m.focus && m.top >= -1 && m.bottom <= m.edge + 1, JSON.stringify(m));
    if (form === 'phone') await shot('settings-devices-type-keyboard');
    await dev.keyboard(false);
    await waitFor(dev.page, () => document.documentElement.getAttribute('data-keyboard') !== 'up', null, 10000, 'the keyboard gone');
    await backTo(dev.page);
  }
}

/* ================================================================ a backup out, then in */
async function backups() {
  await dev.turn('phone');
  const doc = dev.seeded.docs[1].id;
  expect('the studio document is here before', (await api('/studio/api/docs/' + doc)).status === 200);
  await openSection('backups');
  const n0 = dev.calls.length;
  await tap(dev.page, '[data-save="everything"]');
  const saved = await waitFor(dev.page, () => /saved/.test(document.querySelector('#as-backups .as-said').textContent), null, 60000);
  const calls = dev.calls.slice(n0).map(c => c.method);
  const call = dev.calls.slice(n0).find(c => c.method === 'saveUrl');
  const zipPath = call && JSON.parse(call.answer || '{}').path;
  expect('Save… on Everything goes out through ParsehApp.saveUrl, never save() with the bytes',
        saved && calls.includes('saveUrl') && !calls.includes('save') && !!zipPath, JSON.stringify({calls, zipPath}));
  let names = '';
  try {
    names = await new Deno.Command('unzip', {args: ['-l', zipPath], stdout: 'piped'}).output().then(o => new TextDecoder().decode(o.stdout));
  } catch (_) {}
  expect('the file saved is the backup of everything', /parseh-everything\.json/.test(names) && /studio\.zip/.test(names), names.slice(0, 300));
  const days = (await api('/settings/api/backups/state')).body.days;
  expect('the day of the backup is written down (Settings → Backups says it)', days.everything && days.everything.at, JSON.stringify(days.everything));

  const del = await fetch(dev.base + '/studio/api/docs/' + doc, {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}});
  await del.body?.cancel();
  expect('a document deleted', (await api('/studio/api/docs/' + doc)).status === 404, String(del.status));

  await dev.open('/m/settings/backups/');
  await waitFor(dev.page, () => document.querySelector('[data-load="everything"]'));
  dev.queueFiles([zipPath]);
  await tap(dev.page, '[data-load="everything"]');
  const looked = await waitFor(dev.page, () => /It holds/.test((document.querySelector('.dk-sheet.dk-in') || {}).textContent || ''), null, 60000);
  const holds = await dev.page.evaluate(() => (document.querySelector('.dk-sheet.dk-in [data-holds]') || {}).textContent || '');
  expect('the load sheet says what the backup holds before anything is loaded', looked && /2 documents/.test(holds) && /book/.test(holds), holds);
  await shot('settings-backups-load-sheet');
  await tapText(dev.page, sheetSel, 'Load ·');
  const done = await waitFor(dev.page, () => /The backup is loaded/.test(document.querySelector('#as-backups .as-said').textContent), null, 120000);
  expect('the load runs as the server\'s task and ends', done, await dev.page.evaluate(() =>
    document.querySelector('#as-backups .as-said').textContent + ' | ' + (document.querySelector('[data-load-progress]') || {}).textContent));
  expect('A BACKUP OUT THEN IN ROUND-TRIPS: the deleted document is back', (await api('/studio/api/docs/' + doc)).status === 200);
}

/* ================================================================ reading help: sizes, the room */
async function reading(broken = false) {
  await dev.turn('phone');
  let asked = 0;
  await dev.page.route('**/lookup/api/getdict', r => { asked++; return r.fulfill({status: 200, contentType: 'application/json', body: '{"ok":true}'}); });
  try {
    dev.setFree(5e6);
    await openSection('reading');
    // Persian is folded to one row (review lane I, H3): unfolded first, if a redraw has not kept it open
    if (!(await dev.page.evaluate(() => document.querySelector('[data-lang-card="fa"]').open)))
      await tap(dev.page, '[data-lang-card="fa"] > summary');
    await tap(dev.page, '[data-item="dict:fa"] [data-get]');
    await waitFor(dev.page, () => document.querySelector('.dk-sheet.dk-in [data-room]'), null, 5000);
    const m = await dev.page.evaluate(() => {
      const s = document.querySelector('.dk-sheet.dk-in');
      return s ? {size: (s.querySelector('[data-dl]') || {}).textContent, refused: !!s.querySelector('[data-refused]'),
                  room: (s.querySelector('[data-room]') || {}).textContent,
                  get: [...s.querySelectorAll('button')].some(b => /^Get/.test(b.textContent))} : null;
    });
    const ok = expect(`${broken ? 'BROKEN ' : ''}Reading help refuses a dictionary that will not fit (freeSpace 5 MB): no Get, the room said`,
                     m && m.refused && !m.get && /5 MB free/.test(m.room), JSON.stringify(m));
    if (broken) return ok;
    expect('the size is said before (the Persian dictionary, in MB)', m && /MB/.test(m.size), JSON.stringify(m));
    await shot('settings-reading-refused');
    await backTo(dev.page);
    dev.setFree(16e9);
    await tap(dev.page, '[data-item="dict:fa"] [data-get]');
    await waitFor(dev.page, () => document.querySelector('.dk-sheet.dk-in [data-room]'), null, 5000);
    await shot('settings-reading-get-sheet');
    await tapText(dev.page, sheetSel, 'Get');
    // the ask reached the server (the route above answers it)
    await until(() => asked >= 1, 'Get asking the server for the dictionary', {ms: 10000});
    expect('with room, Get asks the server for it (and nothing was asked while refused)', asked === 1, String(asked));
  } finally {
    await dev.page.unroute('**/lookup/api/getdict');
  }
}

/* ================================================================ the review's words (lane I: H1, H2, H3) */
async function words(broken = '') {
  await dev.turn('phone');
  dev.setFree(17.2e9);                            // the bridge's number, unlike the server's disk on purpose
  const server = (await api('/m/settings/api/free')).body.free;
  await dev.open('/m/settings/');
  await waitFor(dev.page, () => window.__appSettings && window.__appSettings.ready);
  await waitFor(dev.page, () => /free/.test((document.querySelector('[data-said=holds]') || {}).textContent || ''), null, 10000);
  const list = await dev.page.evaluate(() => ({
    names: [...document.querySelectorAll('.as-row .as-rname')].map(e => e.textContent),
    holds: document.querySelector('[data-said=holds]').textContent,
    about: document.querySelector('[data-said=about]').textContent}));
  const serverSaid = server >= 1e9 ? (server / 1e9).toFixed(1) + ' GB' : Math.round(server / 1e6) + ' MB';
  // H1: one "free" number, the bridge's, said by the list as what the section holds and what is free
  const h1 = expect(`${broken ? 'BROKEN ' : ''}H1: the list says what this device holds and the bridge's free room ("… here · 17.2 GB free"), never the server's ${serverSaid}`,
    /^\S+ (KB|MB|GB) here · 17\.2 GB free$/.test(list.holds) && (serverSaid === '17.2 GB' || !list.holds.includes(serverSaid)),
    JSON.stringify({holds: list.holds, serverSaid}));
  if (broken === 'h1') return h1;
  // H2 (decision 9): the sections' names; the launcher said in words
  expect('H2: the sections are called "Your computers" and "Work sent to a computer"; no "Devices", no "Jobs"',
    list.names[0] === 'Your computers' && list.names[1] === 'Work sent to a computer' &&
    !list.names.includes('Devices') && !list.names.includes('Jobs'), JSON.stringify(list.names));
  expect('H2: About\'s line says where Parseh runs, not "the app launcher"',
    /· in a test window$/.test(list.about) && !/launcher/.test(list.about), list.about);
  await shot('settings');
  await openSection('holds');
  const held = await dev.page.evaluate(() => document.querySelector('#as-holds .as-body').textContent);
  expect('H1: What this device holds says the same 17.2 GB free once, the server\'s number nowhere',
    (held.match(/17\.2 GB free/g) || []).length === 1 && (serverSaid === '17.2 GB' || !held.includes(serverSaid)),
    held.replace(/\s+/g, ' ').slice(0, 200));
  await shot('settings-holds');
  await openSection('devices');
  const dv = await dev.page.evaluate(() => ({h: document.querySelector('#as-devices h2').textContent,
    why: (document.querySelector('#as-devices [data-sync-why]') || {}).textContent || '',
    all: document.querySelector('#as-devices').textContent}));
  expect('H2: Your computers says what sync does for the person, and no longer how it calls',
    dv.h === 'Your computers' && /^Your books, videos, documents and decks stay the same here and on these computers\. Parseh brings them up to date when it opens and when you tap Sync now\.$/.test(dv.why) &&
    !/never call it/.test(dv.all), JSON.stringify({h: dv.h, why: dv.why}));
  await shot('settings-devices');
  await openSection('jobs');
  expect('H2: the jobs section is headed "Work sent to a computer"',
    await dev.page.evaluate(() => document.querySelector('#as-jobs h2').textContent) === 'Work sent to a computer');
  await shot('settings-jobs');
  await openSection('about');
  const ab = await dev.page.evaluate(() => document.querySelector('#as-about .as-body').textContent);
  expect('H2: About says "In a test window that stands in for the Android app (the launcher)", never "the app launcher" bare',
    /In a test window that stands in for the Android app \(the launcher\)/.test(ab) && !/the app launcher/.test(ab), ab.replace(/\s+/g, ' ').slice(0, 200));
  await shot('settings-about');
  // H3: Reading help, this device's languages first, each folded to one row
  await openSection('reading');
  const rd = await dev.page.evaluate(() => {
    const cards = [...document.querySelectorAll('#as-reading [data-lang-card]')];
    const mine = [...document.querySelectorAll('#as-reading [data-mine] [data-lang-card]')].map(c => c.dataset.langCard);
    const shown = [...document.querySelectorAll('#as-reading [data-mine] [data-lang-card]')];
    return {n: cards.length, mine, folded: cards.every(c => c.tagName === 'DETAILS' && !c.open),
            rows: shown.map(c => c.querySelector('summary').innerText.replace(/\s+/g, ' ').trim()),
            otherClosed: !document.querySelector('#as-reading [data-other]').open,
            // every item of the card: "How common each meaning is" is a count, no download, and is none (data-gc only)
            faItems: document.querySelectorAll('#as-reading [data-lang-card="fa"] [data-item]').length,
            // a closed <details> keeps its content's boxes (content-visibility): checkVisibility says whether it shows
            hidden: !(document.querySelector('[data-item="dict:fa"] [data-get]') || {checkVisibility: () => false}).checkVisibility()};
  });
  expect('H3: every language is one folded row, the others under "Other languages", closed',
    rd.n >= 11 && rd.folded && rd.otherClosed && rd.hidden && rd.rows.length === rd.mine.length, JSON.stringify(rd));
  const fa = rd.rows.find(r => /Persian/.test(r)) || '';
  // "n of N": N is the reading helps the server lists for Persian (five in a0.8.5, six with a0.8.7's own dictionary),
  // read from the card's own rows, never pinned
  const of = fa.match(/Persian (\d+) of (\d+) · .*\d+ MB/);
  expect('H3: this device\'s languages first, Persian among them, its row "Persian · n of N · … MB", N its helps (a size where one is known)',
    rd.mine.includes('fa') && !!of && +of[2] === rd.faItems && +of[1] <= +of[2] && !/unknown/.test(fa),
    fa + ' | helps listed ' + rd.faItems + ' | mine ' + rd.mine.join(','));
  // review mend P11: a language whose own name is its English one is named once ("English", not "English · English")
  const twice = await dev.page.evaluate(() => [...document.querySelectorAll('#as-reading .as-langname')].map(n => n.textContent.trim())
    .filter(t => { const [a, b] = t.split(' · '); return b !== undefined && a.trim().toLowerCase() === b.trim().toLowerCase(); }));
  expect('P11: no language named twice in a row ("English · English")', twice.length === 0, twice.join(' | '));
  await shot('settings-reading');
  await tap(dev.page, '[data-lang-card="fa"] > summary');
  const opened = await dev.page.evaluate(() => {
    const g = document.querySelector('[data-item="dict:fa"] [data-get]');
    return !!g && g.checkVisibility() && document.querySelector('[data-lang-card="fa"]').open;
  });
  expect('H3: a tap on the row unfolds its downloads, each with its Get', opened);
  const small = await dev.page.evaluate(SMALL);
  expect('H3: every tap area in the unfolded Reading help at least 48 px', small.length === 0, small.join(', '));
  await shot('settings-reading-open');
  dev.setFree(16e9);
  return true;
}

/* ================================================================ your prompts */
async function prompts() {
  await dev.turn('phone');
  const made = await api('/settings/api/prompts/save', {surface: 'studio-doc', name: 'My lesson prompt', kind: 'added',
                                                         text: 'Write a short lesson with five new words.'});
  expect('a prompt of mine made (the API)', made.status === 200, JSON.stringify(made.body).slice(0, 200));
  const id = made.body.prompt.id;
  await openSection('prompts');
  const n0 = dev.calls.length;
  await tap(dev.page, `[data-prompt="${id}"] [data-share]`);
  await waitFor(dev.page, () => /share sheet/.test(document.querySelector('#as-prompts .as-said').textContent));
  const share = dev.calls.slice(n0).find(c => c.method === 'share');
  const file = share && JSON.parse(share.answer || '{}').path;
  let json = null;
  try { json = JSON.parse(await Deno.readTextFile(file)); } catch (_) {}
  expect('Share hands the prompt\'s file to ParsehApp.share', !!json && JSON.stringify(json).includes('five new words'), String(file));
  await tap(dev.page, `[data-prompt="${id}"] [data-delete]`);
  await dev.page.waitForSelector(sheetSel, {timeout: 5000});
  await tapText(dev.page, sheetSel, 'Delete');
  await waitFor(dev.page, id => !document.querySelector(`[data-prompt="${id}"]`), id);
  const gone = (await api('/settings/api/prompts/state', {})).body.prompts.every(p => p.name !== 'My lesson prompt');
  expect('Delete asks, then the prompt is gone', gone);
  dev.queueFiles([file]);
  await tap(dev.page, '[data-import]');
  await waitFor(dev.page, () => /is here/.test(document.querySelector('#as-prompts .as-said').textContent));
  const back = (await api('/settings/api/prompts/state', {})).body.prompts.some(p => p.name === 'My lesson prompt');
  expect('"Bring one in" through ParsehApp.pickFile brings it back', back);
}

/* ================================================================ the suite's own proof */
async function brokenRuns() {
  // the bridge without freeSpace: the refusal must not happen
  const bridge = await Deno.readTextFile(new URL('../lib/appbridge.js', import.meta.url));
  const noFree = bridge.replace('freeSpace: function () {', 'freeSpaceGone: function () {');
  await dev.page.route('**/lib/appbridge.js', r => r.fulfill({status: 200, contentType: 'application/javascript', body: noFree}));
  // the broken runs' checks go into the proof's own set: what they find wrong is what is wanted; a run that throws
  // on its way to its check has failed it as well, and says so there
  proof = checks('proof', {quiet: true});
  const errs = dev.page.errors.length;
  const run = fn => fn().then(ok => !ok, e => { proof.failed('BROKEN, thrown before its check: ' + String(e.message || e).split('\n')[0]); return true; });
  const caught1 = await run(() => reading(true));
  const failed1 = proof.failures.length;
  await dev.page.unroute('**/lib/appbridge.js');
  // the kit's back that does not return from the section to the list
  const kit = await Deno.readTextFile(new URL('../lib/devkit.js', import.meta.url));
  const noBack = kit.replace("o.backToA !== false", 'false');
  await dev.page.route('**/lib/devkit.js', r => r.fulfill({status: 200, contentType: 'application/javascript', body: noBack}));
  let caught2 = false;
  try {
    const save = FIVE.slice();
    FIVE.length = 0; FIVE.push('phone');
    caught2 = await run(() => forms(true));
    FIVE.length = 0; FIVE.push(...save);
  } finally { await dev.page.unroute('**/lib/devkit.js'); }
  const failed2 = proof.failures.length;
  // the list's line from the server's free number, as before review lane I: H1 must fail
  const js = await Deno.readTextFile(new URL('../lib/appsettings.js', import.meta.url));
  const oldFree = js.replace("B.freeSpace()]", "getJ('/m/settings/api/free').then(function (j) { return j.free; })]");
  await dev.page.route('**/lib/appsettings.js', r => r.fulfill({status: 200, contentType: 'application/javascript', body: oldFree}));
  let caught3 = false;
  try { caught3 = await run(() => words('h1')); } finally { await dev.page.unroute('**/lib/appsettings.js'); dev.setFree(16e9); }
  const failed3 = proof.failures.length;
  const said = proof.failures.slice();
  proof = null;
  PROOF_ERRORS = [errs, dev.page.errors.length];   // the errors the broken files throw are not the pages'
  console.log('  the proof\'s own record: ' + JSON.stringify({reading: failed1, forms: failed2 - failed1, words: failed3 - failed2}) + ' failures, as wanted');
  // each broken file made a check of its own run fail, and that failure is in the proof's own record
  expect('the suite catches a bridge without freeSpace (the refusal check fails)', noFree !== bridge && caught1 && failed1 >= 1, said.slice(0, failed1));
  expect('the suite catches a kit whose back does not return to the list', noBack !== kit && caught2 && failed2 > failed1, said.slice(failed1, failed2));
  expect('the suite catches the list\'s free number taken from the server beside the bridge\'s (H1)', oldFree !== js && caught3 && failed3 > failed2, said.slice(failed2, failed3));
}

async function index() {
  if (!SHOTS) return;
  const names = [...new Set(shots.map(s => s.name))];
  const html = `<!doctype html><meta charset="utf-8"><title>a0.7.1 3A built</title>
<style>body{font:14px system-ui;margin:16px;background:#f3eff1}h2{margin:24px 0 6px}figure{display:inline-block;vertical-align:top;margin:6px}
img{max-width:300px;max-height:640px;border:1px solid #ccc;background:#fff}figcaption{font-size:12px;color:#555}</style>
<h1>a0.7.1 lane 3A, as built: Settings in the app, the hub's door, Add on the shelves</h1>
<p>Made by tests/app_settings.mjs (SHOTS=…) through the launcher, the seeded tree, the device's limits on, a computer paired.
${counts().passed} checks passed, ${counts().failed} failed.</p>
${names.map(n => `<h2>${n}</h2>` + shots.filter(s => s.name === n).map(s =>
  `<figure><a href="${s.file}"><img src="${s.file}" loading="lazy"></a><figcaption>${FORMS[s.form].label}</figcaption></figure>`).join('')).join('\n')}`;
  await Deno.writeTextFile(SHOTS + '/index.html', html);
}

let crashed = null;
let PROOF_ERRORS = [0, 0];
// ONLY=pairing,backups runs just those steps (while working on one); the full suite runs them all
const ONLY = (Deno.env.get('ONLY') || '').split(',').filter(Boolean);
const step = async (name, fn) => { if (!ONLY.length || ONLY.includes(name)) await fn(); };
try {
  await step('hub', hubAndShelves);
  await step('pairing', pairing);
  await step('questions', questions);
  await step('draft', pairDraft);
  await step('forms', () => forms());
  await step('keyboard', keyboard);
  await step('backups', backups);
  await step('words', () => words());
  await step('versions', aboutVersions);
  await step('reading', () => reading());
  await step('prompts', prompts);
  await step('broken', brokenRuns);
  await index();
} catch (e) {
  crashed = e;
  console.log('CRASHED', e.stack || e);
} finally {
  const errs = (dev.page.errors || []).filter((_, i) => !(i >= PROOF_ERRORS[0] && i < PROOF_ERRORS[1]));
  expect('no error on any page', errs.length === 0, errs.join(' | '));
  await dev.close();
}
if (crashed) check(false, 'the suite ran to its end', String(crashed.stack || crashed).slice(0, 600));
done();
