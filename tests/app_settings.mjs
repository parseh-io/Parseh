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

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_settings.mjs

   ITS WAITS (a0.8.8): no fixed pause.  A page or a section opened is waited for until it is drawn, all it asked
   answered; a tap waits for the kit to be at rest before it and after it; back, until it has done its step; a sync,
   until what it brings is there, none under way when a change is made (tests/lib/kitrest.mjs).  What a check reads is waited for first, and a
   wait that ends without it leaves the check to say so.

   ITS PROOF (brokenRuns): the three expressions it proves -- refusal(), backFrom(), freeLine() -- are functions that
   answer {ok, seen}: the suite's check and the proof ask the same one, and only the check writes it down.  Only that
   answer counts as caught: a broken run that stops for another reason stops the suite. */
import { startDevice, FORMS } from './lib/applaunch.mjs';
import { check, counts, done, failed, helper, onPage as onPageFor, still, until } from './lib/check.mjs';
import { lose, named, WAYS } from './lib/lostanswer.mjs';
import { asked, backStep, drawn, soft, soon, syncOver, tapOn } from './lib/kitrest.mjs';

// this suite's ordinary limit for a wait, 15 s, where a call names no other
const onPage = (page, pred, arg, what, {ms = 15000} = {}) => onPageFor(page, pred, arg, what, {ms});

const FIVE = ['phone', 'phone-sideways', 'tablet', 'tablet-sideways', 'split'];
const SECTIONS = ['devices', 'jobs', 'holds', 'backups', 'reading', 'languages', 'prompts', 'about'];
const SHOTS = Deno.env.get('SHOTS') || '';
const HOME = Deno.env.get('HOME');
const TMP = Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp';
await Deno.mkdir(TMP, {recursive: true});
// a folder of this run's own, so that two runs at once are two (the launcher makes it anew, and takes it away)
const dev = await startDevice({form: 'phone', partner: true, headless: true,
                               run: await Deno.makeTempDir({dir: TMP, prefix: 'app-settings-'}), keep: !!Deno.env.get('KEEP')});
asked(dev.page);                                 // what the page asks is followed from its first page on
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
// the target brought to the middle first: a bar or the floating "+ Add" never lies over it there
const tap = (sel, what) => tapOn(dev.page, sel, what, {center: true});
async function tapText(scope, text) {
  const starts = new RegExp('^\\s*' + text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  await tap(dev.page.locator(`${scope} button, ${scope} a`).filter({hasText: starts, visible: true}).first(), `the button "${text}"`);
}
const sheetSel = '.dk-sheet.dk-in';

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
      check(line.endsWith(short) && long === detail, 'Settings list and About identify ' + (version || 'a browser'), {line, long});
    } finally { await ctx.close(); }
  }
}
const listReady = () => onPage(dev.page, () => window.__appSettings && window.__appSettings.ready, null, 'the list of Settings ready');
// a line or a card the last launch knew is drawn at once, faded, until this launch's answer replaces it
const thisLaunch = (where, what, ms) => onPage(dev.page, sel => !document.querySelector(sel), where + '[data-last-known]', what + ' as this launch says it', {ms});
async function listDrawn(what) {
  await listReady();
  await thisLaunch('.as-row ', what);
  await drawn(dev.page, what);
}
async function sectionIn(id) {
  await onPage(dev.page, id => { const s = document.querySelector('#as-' + id + '.as-open .as-body'); return s && s.children.length > 0; },
    id, 'the section ' + id + ' open, with its content');
  // "Your computers" is drawn again when its overview comes, which waits for a sync under way
  if (id === 'devices') await thisLaunch('#as-devices ', 'Your computers', 90000);
  await drawn(dev.page, 'the section ' + id, {ms: id === 'devices' ? 90000 : 30000});
}
async function openSection(id) {
  await dev.open('/m/settings/' + id + '/');
  await sectionIn(id);
}
const saidIn = (id, re, what, ms) => soon(dev.page, ([id, re]) => new RegExp(re).test(document.querySelector('#as-' + id + ' .as-said').textContent),
  [id, re.source], what, {ms});
const sheetIn = (sel, what) => onPage(dev.page, sel => !!document.querySelector('.dk-sheet.dk-in ' + sel), sel, what, {ms: 5000});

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
  await onPage(dev.page, () => document.fonts.status === 'loaded', null, 'the hub\'s fonts');
  const boxes = () => dev.page.locator('.hub-mobile .m-door').evaluateAll(nodes => nodes.map(el => {
    const box = el.getBoundingClientRect();
    return [box.x, box.y, box.width, box.height];
  }));
  const before = await still(boxes, 'the hub\'s doors before the reminder', {quiet: 300});
  release();
  await dev.page.unroute(summary, hold);
  await soon(dev.page, () => {
    const badge = document.querySelector('.app-settings-door [data-settings-backup]');
    return badge && badge.textContent === 'No backup yet of what you made here' && !badge.hasAttribute('data-settings-backup-pending');
  }, null, 'the backup reminder on the door');
  const hub = await dev.page.evaluate(() => {
    const more = document.querySelector('.hub-mobile .m-more-doors');
    const d = document.querySelector('a.app-settings-door');
    const warning = d && d.querySelector('.tag.app-warn[data-settings-backup]');
    return {first: more && more.firstElementChild === d, href: d && d.getAttribute('href'),
            warn: warning && warning.textContent, border: warning && getComputedStyle(warning).borderTopColor,
            visible: !!(d && d.getClientRects().length)};
  });
  check(hub.first && hub.visible && hub.href === '/m/settings/', 'the hub: the Settings door is the first of the lower doors', hub);
  check(hub.warn === 'No backup yet of what you made here' && hub.border === 'rgb(183, 121, 31)', 'the hub: the backup reminder (decision 5) is on the door, in amber', hub);
  const after = await still(boxes, 'the hub\'s doors after the reminder', {quiet: 300});
  check(JSON.stringify(before) === JSON.stringify(after), 'the hub: every door keeps its place and size when the backup reminder arrives', {before, after});
  await shot('hub');
  await tap('a.app-settings-door');
  await soon(dev.page, () => location.pathname === '/m/settings/' && !!document.querySelector('.as-row'), null, 'Settings opened by the door');
  check(new URL(dev.page.url()).pathname === '/m/settings/', 'the hub: a tap on the door opens Settings', dev.page.url());

  const want = {'/m/books/': '/m/books/add/', '/m/videos/': '/m/videos/add/', '/studio/': '/m/docs/add/', '/exercises/': '/m/decks/add/'};
  const faceOf = {};
  for (const form of ['phone', 'tablet']) {
    await dev.turn(form);
    for (const [shelf, to] of Object.entries(want)) {
      await dev.open(shelf);
      await onPage(dev.page, () => !!document.querySelector('[data-app-add]'), null, form + ' ' + shelf + ': its Add');
      await drawn(dev.page, form + ' ' + shelf);
      const m = await dev.page.evaluate(() => {
        const vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
        const fab = document.querySelector('.app-add-fab'), side = document.querySelector('.app-add-side');
        const r = fab && vis(fab) ? fab.getBoundingClientRect() : null;
        return {fab: vis(fab), side: vis(side), href: (vis(fab) ? fab : side || {}).getAttribute?.('href'),
                low: r ? r.bottom > innerHeight * 0.85 && r.right > innerWidth * 0.6 : null, h: r ? r.height : null,
                w: innerWidth, sideways: Math.round(document.scrollingElement.scrollWidth - innerWidth)};
      });
      if (form === 'phone')
        check(m.fab && !m.side && m.low && m.h >= 55 && m.href === to, `${form} ${shelf}: "+ Add" floats low at the right, 56 px, to ${to}`, m);
      else
        check(m.side && !m.fab && m.href === to, `${form} ${shelf}: Add beside the title, no floating button, to ${to}`, m);
      check(m.sideways <= 1, `${form} ${shelf}: no sideways scroll`, m);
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
      check(hd.head && hd.title === title && hd.tag === 'H1', `${form} ${shelf}: the kit's shelf head, its title "${title}" an h1`, hd);
      faceOf[form + shelf] = hd.face;
      check(hd.chips >= 2 && hd.oneRow && hd.scrolls === 'auto' && hd.wrap === 'nowrap' && hd.chipMin >= 47.5, `${form} ${shelf}: the chips in one row that scrolls sideways, each 48 px`, hd);
      if (form === 'phone')
        check(hd.fab === '+ Add' && hd.fabName === 'Add ' + what && hd.side === null, `${form} ${shelf}: the floating door says "+ Add", named "Add ${what}"`, hd);
      else
        check(hd.side === '+ Add ' + what && hd.sideInRow && hd.fab === null, `${form} ${shelf}: "+ Add ${what}" beside the title, no floating door`, hd);
      // review mend T4: one h1 that says the shelf's title (the library's was drawn twice on a tablet)
      const h1s = await dev.page.evaluate(t => [...document.querySelectorAll('main h1')].filter(h => h.getClientRects().length && h.textContent.trim() === t).length, title);
      check(h1s === 1, `${form} ${shelf}: T4 one h1 "${title}"`, h1s);
      if (shelf === '/m/books/') await shot('books');
    }
    const faces = new Set(Object.entries(faceOf).filter(([k]) => k.startsWith(form + '/')).map(([, v]) => v));
    check(faces.size === 1, `${form}: the four shelves' titles in one face and size`, faceOf);
  }
  /* review lane F2 (D4): the studio's library: its search behind 🔍 (the field, a 48-px switch, the order), and
     each card ONE date, said as words */
  for (const form of ['phone', 'tablet-sideways']) {
    await dev.turn(form);
    await dev.open('/studio/');
    await onPage(dev.page, () => !!document.querySelector('#app-libfind') && !!document.querySelector('#cards .card'), null, form + ' /studio/: its cards and its 🔍');
    await drawn(dev.page, form + ' /studio/');
    const lib = await dev.page.evaluate(() => {
      const vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
      const dates = [...document.querySelectorAll('#cards .card .dates')].map(d => d.textContent.trim());
      return {field: vis(document.querySelector('#search')), switchOn: vis(document.querySelector('#intext')),
              sort: vis(document.querySelector('#sort')), first: (document.querySelector('main').innerText || '').split('\n')[0],
              dates, top: Math.round(document.querySelector('#cards').getBoundingClientRect().top)};
    });
    check(!lib.field && !lib.switchOn && !lib.sort, `${form} /studio/: no search rows before the list until 🔍 (field, switch and order hidden)`, lib);
    check(lib.dates.length > 0 && lib.dates.every(d => /^changed (just now|\d+ min ago|\d+ h ago|yesterday|\d+ days ago|on .+)$/.test(d)), `${form} /studio/: each card says one date, in words ("changed 3 h ago")`, lib.dates);
    await tap('#app-libfind');
    await soon(dev.page, () => document.querySelector('#app-libfind').getAttribute('aria-expanded') === 'true' && document.activeElement && document.activeElement.id === 'search',
      null, form + ' /studio/: the search open, its field focused');
    await drawn(dev.page, form + ' /studio/, its search open');
    const open = await dev.page.evaluate(() => {
      const r = s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const b = e.getBoundingClientRect(); return {h: Math.round(b.height), top: Math.round(b.top)}; };
      const sw = document.querySelector('#intext');
      return {expanded: document.querySelector('#app-libfind').getAttribute('aria-expanded'), field: r('#search'),
              label: r('label.app-libswitch'), sw: r('#intext'), role: sw && sw.getAttribute('role'), sort: r('#sort'),
              focused: document.activeElement && document.activeElement.id, inHead: !!document.querySelector('.dk-shelfhead #search')};
    });
    check(open.expanded === 'true' && open.inHead && open.field && open.label && open.label.h >= 47.5 && open.sw && open.sw.h >= 47.5 &&
          open.role === 'switch' && open.sort && open.sort.h >= 47.5 && open.field.top < open.label.top && open.label.top < open.sort.top, `${form} /studio/: 🔍 opens the field in the head, "Search in the text too" a 48-px switch, then the order`, open);
    check(open.focused === 'search', `${form} /studio/: the field takes the focus`, open);
    const titles = () => dev.page.evaluate(() => [...document.querySelectorAll('#cards .card h3')].map(h => h.textContent.trim()));
    const all = await titles();
    await dev.page.keyboard.type('phone');
    await soon(dev.page, () => { const t = [...document.querySelectorAll('#cards .card h3')].map(h => h.textContent); return t.length > 0 && t.every(x => /phone/i.test(x)); },
      null, form + ' /studio/: the cards that say "phone", alone');
    await drawn(dev.page, form + ' /studio/, searched');
    const found = await titles();
    check(found.length >= 1 && found.every(t => /phone/i.test(t)), `${form} /studio/: the moved field still searches (the page's own handler)`, found);
    await dev.page.fill('#search', '');
    await onPage(dev.page, n => document.querySelectorAll('#cards .card h3').length === n, all.length, form + ' /studio/: every card back, the search emptied');
  }
  await dev.turn('tablet-sideways');
  await dev.open('/m/books/');
  await onPage(dev.page, () => document.querySelectorAll('.app-group').length > 0, null, 'tablet sideways /m/books/: its groups');
  await drawn(dev.page, 'tablet sideways /m/books/');
  const rows = await dev.page.evaluate(() => {
    const tops = new Set([...document.querySelectorAll('.app-group')].filter(g => !g.hidden).map(g => Math.round(g.getBoundingClientRect().top)));
    return {groups: document.querySelectorAll('.app-group').length, rows: tops.size};
  });
  check(rows.groups > 3 && rows.rows < rows.groups, 'tablet sideways /m/books/: the language groups sit side by side as blocks', rows);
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
  await tap('[data-paste]');
  await sheetIn('input', 'the sheet that takes what the computer shows');
  await shot('settings-devices-paste');
  await dev.page.fill(sheetSel + ' input', payload);
  await tapText(sheetSel, 'Next');
  await onPage(dev.page, () => /Pair with the Parseh at/.test((document.querySelector('.dk-sheet.dk-in') || {}).textContent || ''), null, 'the question "Pair with the Parseh at …?"');
  // a0.7.3 P4: the page tells the shell that notifications start to matter, with the sentence that says why
  await dev.page.evaluate(() => { window.__wants = [];
    window.addEventListener('parseh:wants-notifications', e => window.__wants.push(e.detail)); });
  await tapText(sheetSel, 'Pair');
  const paired = await soon(dev.page, () => /Paired with/.test(document.querySelector('#as-devices .as-said').textContent) &&
                                           !!document.querySelector('[data-partner]'), null, 'the computer paired and drawn', {ms: 40000});
  const after = (await api('/settings/api/devices/state', {})).body.partners;
  const wants = await dev.page.evaluate(() => window.__wants);
  // the first sync may tell it first (lib/syncprogress.js, reason 'sync'): its record can come before the pairing's
  // answer does, so the pairing's own word is looked for among them, not at their head
  check((w => w && /notification/.test(w.text) && w.why === w.text)(wants.find(w => w.reason === 'pairing')), 'pairing tells the shell that notifications start to matter (parseh:wants-notifications, with its reason)', wants.map(w => w.reason));
  check(paired && before === 0 && after.length === 1, 'pairing by a pasted payload really pairs: the partner is listed by the server and drawn', {before, after: after.length, said: await dev.page.evaluate(() => document.querySelector('#as-devices .as-said').textContent)});
  // the device's name comes from the app (PARSEH_APP_NAME, which the launcher gives), never the host's "localhost"
  const me = (await api('/settings/api/devices/state', {})).body;
  const seen = ((await dev.partnerPost('/settings/api/devices/state')).body.partners || []).map(p => p.name);
  check((me.this || {}).name === 'Launcher phone' && seen.includes('Launcher phone'), 'the device is named by the app ("Launcher phone"), here and on the computer it paired with', {me: (me.this || {}).name, seen});
  // the section is redrawn as the first sync after pairing goes on (its overview waits for the exchange while the
  // seeded shelf is sent): wait for it rather than catch it half drawn
  const bg = await soon(dev.page, () => !!document.querySelector('[data-background] input[value="hourly-wifi"]'), null, 'Syncing in the background drawn', {ms: 90000});
  check(bg, 'Syncing in the background is drawn once a computer is paired (the bridge offers it)', await dev.page.evaluate(() => (document.querySelector('#as-devices .as-said') || {}).textContent + ' | partners drawn: ' +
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
  // 60 s, as it always was: a document later than that is a red to be looked into (late, or a sync that stands still?)
  // What it was doing then is said with it: the computer's load, the work under way on the device as it answers at
  // once (/__work), and each side's own account, which may wait for the exchange and is waited for 10 s
  const doing = async () => {
    const load = Deno.loadavg().map(x => x.toFixed(1)).join(' '), work = (await api('/__work')).body;
    const account = ask => Promise.race([ask('/settings/api/devices/overview').then(r => r.body.status, String), new Promise(r => setTimeout(r, 10000, 'no answer in 10 s'))]);
    const [here, there] = await Promise.all([account(dev.devicePost), account(dev.partnerPost)]);
    return 'load ' + load + '; under way: ' + JSON.stringify(work) + '; the device: ' + JSON.stringify(here) + '; the computer: ' + JSON.stringify(there);
  };
  check(await soft(until(() => exists(P), 'the document on the computer', {ms: 60000, show: doing})), 'the document reached the computer by the first sync', P);
  await syncOver(dev);                           // and what is changed below is seen by a sync that begins after it
  const text = await Deno.readTextFile(Dv);
  const lines = text.split('\n'), at = lines.findIndex((l, i) => i > 4 && l.trim() && !l.startsWith('#') && !l.startsWith('---'));
  const edit = (t, word) => { const ls = t.split('\n'); ls[at] = ls[at] + ' ' + word; return ls.join('\n'); };
  await Deno.writeTextFile(Dv, edit(text, 'edited on the phone'));
  await Deno.writeTextFile(P, edit(await Deno.readTextFile(P), 'edited on the computer'));
  await api('/settings/api/devices/sync-now', {});
  const ov = await soft(until(async () => { const b = (await api('/settings/api/devices/overview', {})).body;
                                            return (b.settled || []).length ? b : null; }, 'the overview to say what the sync settled', {ms: 60000}));
  check(ov && !('questions' in ov), 'nothing is asked: the overview has no questions', Object.keys(ov || {}));
  check(ov && ov.settled.length === 1 && ov.settled[0].what === 'newer', 'the same line edited on both sides is settled by sync, in one line', ov && ov.settled);
  await api('/settings/api/devices/sync-now', {});
  check(await soft(until(async () => (await Deno.readTextFile(Dv)) === (await Deno.readTextFile(P)), 'both sides the same', {ms: 30000})), 'and both sides hold the same version');
  if (!ov) return;
  for (const form of ['phone', 'tablet']) {
    await dev.turn(form);
    await openSection('devices');
    const got = await soon(dev.page, () => !!document.querySelector('#as-devices [data-settled-card] li[data-settled]'), null, form + ': the card Settled by sync', {ms: 8000}) &&
      await dev.page.evaluate(() => ({text: document.querySelector('#as-devices [data-settled-card] li[data-settled]').textContent,
                                      sideways: Math.round(document.scrollingElement.scrollWidth - innerWidth)}));
    check(got && /changed here and on .*(newer)/.test(got.text), `${form}: Settled by sync says what happened in one line`, got);
    check(got && got.sideways <= 1, `${form}: no sideways scroll`, got);
    await shot('settings-devices-settled');
    await backStep(dev, form + ': back from Your computers');
  }
  await dev.turn('phone');
}

/* ================================================================ the typed code's draft survives a reload and a restart */
async function pairDraft() {
  await dev.turn('phone');
  const KEY = '/__drafts/' + encodeURIComponent('settings:pair-typed');
  const open = async () => {
    await openSection('devices');
    // paired by now: "Syncing in the background" is above the pairing card, and is drawn when the overview has come
    // back, which moves the button: it is there before the tap is made (a0.7.5 P4: the tap met the radio in its place)
    await onPage(dev.page, () => !!document.querySelector('[data-bg] [data-background]'), null, 'Syncing in the background drawn', {ms: 20000});
    // the draft is asked of the server as the sheet opens
    const [, answer] = await Promise.all([tap('[data-type]', '"Type its code"'),
      dev.page.waitForResponse(r => new URL(r.url()).pathname === KEY && r.request().method() === 'GET')]);
    await answer.finished();
    await sheetIn('[data-code]', 'the sheet "Type its code"');
  };
  const read = () => dev.page.evaluate(() => { const s = document.querySelector('.dk-sheet.dk-in');
    return {code: s.querySelector('[data-code]').value, address: s.querySelector('[data-address]').value, fp: s.querySelector('[data-fp]').value}; });
  const typed = {code: 'K7QM2X', address: '192.168.1.40:7654', fp: 'ab12'};
  await open();
  await dev.page.fill(sheetSel + ' [data-code]', typed.code);
  await dev.page.fill(sheetSel + ' [data-address]', typed.address);
  await dev.page.fill(sheetSel + ' [data-fp]', typed.fp);
  await until(async () => JSON.stringify(((await api(KEY)).body.draft || {}).value) === JSON.stringify(typed), 'the draft on the server, as typed',
    {ms: 15000, show: async () => JSON.stringify((await api(KEY)).body)});
  await dev.page.reload();
  await open();
  const back = what => soon(dev.page, t => { const s = document.querySelector('.dk-sheet.dk-in');
    return s && s.querySelector('[data-code]').value === t.code && s.querySelector('[data-address]').value === t.address && s.querySelector('[data-fp]').value === t.fp; }, typed, what);
  await back('what was typed, after a reload');
  const r1 = await read();
  check(JSON.stringify(r1) === JSON.stringify(typed), 'the typed code, address and fingerprint come back after a reload', r1);
  await dev.killBySystem();
  await open();
  await back('what was typed, after the server was started again');
  const r2 = await read();
  check(JSON.stringify(r2) === JSON.stringify(typed), 'and after the server is killed and started again (stopped by the system)', r2);
  await tapText(sheetSel, 'Cancel');
}

/* ================================================================ every form */
/* back from an open section, where the list is not beside it -> {ok, seen} (brokenRuns() asks it too) */
async function backFrom(form, id) {
  const back = await soft(backStep(dev, `${form} ${id}: back`));      // false: back changed nothing
  // the list's address follows its pane by a moment (lib/appsettings.js looks every 200 ms)
  await soon(dev.page, () => { const pane = n => document.querySelector(`[data-pane=${n}]`);
    return !!pane('a') && !!pane('a').offsetParent && !pane('b').offsetParent && location.pathname === '/m/settings/'; }, null, `${form} ${id}: the list back`, {ms: 5000});
  // a back that left Settings altogether finds no panes
  const st = await dev.page.evaluate(() => { const shown = n => { const p = document.querySelector(`[data-pane=${n}]`); return p ? !!p.offsetParent : null; };
    return {list: shown('a'), sec: shown('b'), path: location.pathname}; });
  return {ok: st.list === true && st.sec === false && st.path === '/m/settings/', seen: {...st, back}};
}
async function sectionByRow(id) {
  await dev.open('/m/settings/');
  await listDrawn('the list of Settings');
  await tap(`.as-row[data-go="${id}"]`);
  await sectionIn(id);
}
async function forms() {
  for (const form of FIVE) {
    await dev.turn(form);
    await dev.open('/m/settings/');
    await listDrawn(form + ': the list of Settings');
    const two = await dev.page.evaluate(() => document.querySelector('#as-panes').classList.contains('dk-two'));
    const expectTwo = form === 'tablet' || form === 'tablet-sideways';
    check(two === expectTwo, `${form}: the list beside the section only on a tablet (720 px and more)`, two);
    const small = await dev.page.evaluate(SMALL);
    check(small.length === 0, `${form}: every tap area on the list at least 48 px`, small);
    const over = await dev.page.evaluate(SIDEWAYS);
    check(over <= 1, `${form}: no sideways scroll on the list`, over);
    await shot('settings');
    for (const id of SECTIONS) {
      if (two) await openSection(id);
      else await sectionByRow(id);
      const small = await dev.page.evaluate(SMALL);
      check(small.length === 0, `${form} ${id}: every tap area at least 48 px`, small);
      const over = await dev.page.evaluate(SIDEWAYS);
      check(over <= 1, `${form} ${id}: no sideways scroll`, over);
      await shot('settings-' + id);
      if (!two) {
        const b = await backFrom(form, id);
        check(b.ok, `${form} ${id}: back returns from the section to the list`, b.seen);
      }
    }
  }
}

/* ================================================================ the keyboard */
async function keyboard() {
  for (const form of ['phone', 'phone-sideways', 'tablet-sideways']) {
    await dev.turn(form);
    await openSection('devices');
    await tap('[data-type]');
    await sheetIn('[data-code]', form + ': the sheet "Type its code"');
    await tap(sheetSel + ' [data-code]');
    const before = await dev.page.evaluate(() => document.documentElement.getAttribute('data-form'));
    await dev.keyboard(true);
    await soon(dev.page, () => document.documentElement.getAttribute('data-keyboard') === 'up', null, form + ': the page knows the keyboard is up');
    // the kit brings the field into view a moment after it
    await still(() => dev.page.evaluate(() => { const r = document.querySelector('.dk-sheet.dk-in [data-code]').getBoundingClientRect(), vv = visualViewport;
      return [r.top, r.bottom, vv.offsetTop + vv.height]; }), form + ': the field over the keyboard', {quiet: 300});
    const m = await dev.page.evaluate(() => {
      const f = document.querySelector('.dk-sheet.dk-in [data-code]'), r = f.getBoundingClientRect(), vv = visualViewport;
      return {form: document.documentElement.getAttribute('data-form'), kb: document.documentElement.getAttribute('data-keyboard'),
              focus: document.activeElement === f, top: r.top, bottom: r.bottom, edge: vv.offsetTop + vv.height};
    });
    check(m.form === before && m.kb === 'up' && m.focus && m.top >= -1 && m.bottom <= m.edge + 1, `${form}: the keyboard up in "Type its code" leaves the form ${before}, the field in view`, m);
    if (form === 'phone') await shot('settings-devices-type-keyboard');
    await dev.keyboard(false);
    await onPage(dev.page, () => !document.documentElement.hasAttribute('data-keyboard'), null, form + ': the keyboard gone');
    await backStep(dev, form + ': the sheet "Type its code" closed by back');
  }
}

/* ================================================================ a backup out, then in */
async function backups() {
  await dev.turn('phone');
  const doc = dev.seeded.docs[1].id;
  check((await api('/studio/api/docs/' + doc)).status === 200, 'the studio document is here before');
  await openSection('backups');
  const n0 = dev.calls.length;
  await tap('[data-save="everything"]');
  const saved = await saidIn('backups', /saved/, 'the backup of everything saved', 60000);
  const calls = dev.calls.slice(n0).map(c => c.method);
  const call = dev.calls.slice(n0).find(c => c.method === 'saveUrl');
  const zipPath = call && JSON.parse(call.answer || '{}').path;
  check(saved && calls.includes('saveUrl') && !calls.includes('save') && !!zipPath, 'Save… on Everything goes out through ParsehApp.saveUrl, never save() with the bytes', {calls, zipPath});
  const names = zipPath ? (await helper('the list of what the backup holds', 'unzip', ['-l', zipPath])).out : '';
  check(/parseh-everything\.json/.test(names) && /studio\.zip/.test(names), 'the file saved is the backup of everything', names);
  const days = (await api('/settings/api/backups/state')).body.days;
  check(days.everything && days.everything.at, 'the day of the backup is written down (Settings → Backups says it)', days.everything);

  const del = await fetch(dev.base + '/studio/api/docs/' + doc, {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}});
  await del.body?.cancel();
  check((await api('/studio/api/docs/' + doc)).status === 404, 'a document deleted', del.status);

  await dev.open('/m/settings/backups/');
  await onPage(dev.page, () => !!document.querySelector('[data-load="everything"]'), null, 'Load… on Everything');
  await sectionIn('backups');
  dev.queueFiles([zipPath]);
  await tap('[data-load="everything"]');
  const looked = await soon(dev.page, () => /It holds/.test((document.querySelector('.dk-sheet.dk-in') || {}).textContent || ''), null, 'the sheet that says what the backup holds', {ms: 60000});
  const holds = await dev.page.evaluate(() => (document.querySelector('.dk-sheet.dk-in [data-holds]') || {}).textContent || '');
  check(looked && /2 documents/.test(holds) && /book/.test(holds), 'the load sheet says what the backup holds before anything is loaded', holds);
  await shot('settings-backups-load-sheet');
  await tapText(sheetSel, 'Load ·');
  const loaded = await saidIn('backups', /The backup is loaded/, 'the backup loaded', 120000);
  check(loaded, 'the load runs as the server\'s task and ends', await dev.page.evaluate(() =>
    document.querySelector('#as-backups .as-said').textContent + ' | ' + (document.querySelector('[data-load-progress]') || {}).textContent));
  check((await api('/studio/api/docs/' + doc)).status === 200, 'A BACKUP OUT THEN IN ROUND-TRIPS: the deleted document is back');
}

/* ================================================================ reading help: sizes, the room */
const roomSaid = () => onPage(dev.page, () => !!document.querySelector('.dk-sheet.dk-in [data-room]'), null, 'the sheet of the download, with its line about the room', {ms: 5000});
/* the Persian dictionary asked for with 5 MB free: what its sheet says -> {ok, seen} (brokenRuns() asks it too, with
   `opened`: a broken bridge opens no sheet at all, and says so in an error of the page) */
async function refusal(opened = roomSaid) {
  dev.setFree(5e6);
  await openSection('reading');
  // Persian is folded to one row (review lane I, H3): unfolded first, if a redraw has not kept it open
  if (!(await dev.page.evaluate(() => document.querySelector('[data-lang-card="fa"]').open))) {
    await tap('[data-lang-card="fa"] > summary');
    await onPage(dev.page, () => document.querySelector('[data-lang-card="fa"]').open, null, 'the row Persian unfolded');
  }
  // the wait begins before the tap: the page's errors are counted from here
  await Promise.all([opened(), tap('[data-item="dict:fa"] [data-get]')]);
  const m = await dev.page.evaluate(() => {
    const s = document.querySelector('.dk-sheet.dk-in');
    return s ? {size: (s.querySelector('[data-dl]') || {}).textContent, refused: !!s.querySelector('[data-refused]'),
                room: (s.querySelector('[data-room]') || {}).textContent,
                get: [...s.querySelectorAll('button')].some(b => /^Get/.test(b.textContent))} : null;
  });
  return {ok: !!m && m.refused && !m.get && /5 MB free/.test(m.room), seen: m};
}
async function reading() {
  await dev.turn('phone');
  let gets = 0;
  await dev.page.route('**/lookup/api/getdict', r => { gets++; return r.fulfill({status: 200, contentType: 'application/json', body: '{"ok":true}'}); });
  try {
    const {ok, seen: m} = await refusal();
    check(ok, 'Reading help refuses a dictionary that will not fit (freeSpace 5 MB): no Get, the room said', m);
    check(m && /MB/.test(m.size), 'the size is said before (the Persian dictionary, in MB)', m);
    await shot('settings-reading-refused');
    await backStep(dev, 'the sheet of the refused download closed by back');
    dev.setFree(16e9);
    await tap('[data-item="dict:fa"] [data-get]');
    await roomSaid();
    await shot('settings-reading-get-sheet');
    await tapText(sheetSel, 'Get');
    await soft(until(() => gets > 0, 'the server asked for the dictionary', {ms: 15000}));
    await drawn(dev.page, 'Reading help, the dictionary asked for');      // a second asking would have been made by now
    check(gets === 1, 'with room, Get asks the server for it (and nothing was asked while refused)', gets);
  } finally {
    await dev.page.unroute('**/lookup/api/getdict');
  }
}

/* ================================================================ the review's words (lane I: H1, H2, H3) */
/* the list's line about this device's room, the bridge's number unlike the server's disk on purpose
   -> {ok, seen, list} (brokenRuns() asks it too) */
async function freeLine() {
  dev.setFree(17.2e9);
  const server = (await api('/m/settings/api/free')).body.free;
  await dev.open('/m/settings/');
  await listReady();
  await onPage(dev.page, () => /free/.test((document.querySelector('[data-said=holds]') || {}).textContent || ''), null, 'the line about the room of this device', {ms: 10000});
  await drawn(dev.page, 'the list of Settings');
  const list = await dev.page.evaluate(() => ({
    names: [...document.querySelectorAll('.as-row .as-rname')].map(e => e.textContent),
    holds: document.querySelector('[data-said=holds]').textContent,
    about: document.querySelector('[data-said=about]').textContent}));
  const serverSaid = server >= 1e9 ? (server / 1e9).toFixed(1) + ' GB' : Math.round(server / 1e6) + ' MB';
  return {ok: /^\S+ (KB|MB|GB) here · 17\.2 GB free$/.test(list.holds) && (serverSaid === '17.2 GB' || !list.holds.includes(serverSaid)),
          seen: {holds: list.holds, serverSaid}, list, serverSaid};
}
async function words() {
  await dev.turn('phone');
  // H1: one "free" number, the bridge's, said by the list as what the section holds and what is free
  const {ok, seen, list, serverSaid} = await freeLine();
  check(ok, `H1: the list says what this device holds and the bridge's free room ("… here · 17.2 GB free"), never the server's ${serverSaid}`, seen);
  // H2 (decision 9): the sections' names; the launcher said in words
  check(list.names[0] === 'Your computers' && list.names[1] === 'Work sent to a computer' &&
    !list.names.includes('Devices') && !list.names.includes('Jobs'), 'H2: the sections are called "Your computers" and "Work sent to a computer"; no "Devices", no "Jobs"', list.names);
  check(/· in a test window$/.test(list.about) && !/launcher/.test(list.about), 'H2: About\'s line says where Parseh runs, not "the app launcher"', list.about);
  await shot('settings');
  await openSection('holds');
  const held = await dev.page.evaluate(() => document.querySelector('#as-holds .as-body').textContent);
  check((held.match(/17\.2 GB free/g) || []).length === 1 && (serverSaid === '17.2 GB' || !held.includes(serverSaid)), 'H1: What this device holds says the same 17.2 GB free once, the server\'s number nowhere', held.replace(/\s+/g, ' '));
  await shot('settings-holds');
  await openSection('devices');
  const dv = await dev.page.evaluate(() => ({h: document.querySelector('#as-devices h2').textContent,
    why: (document.querySelector('#as-devices [data-sync-why]') || {}).textContent || '',
    all: document.querySelector('#as-devices').textContent}));
  check(dv.h === 'Your computers' && /^Your books, videos, documents and decks stay the same here and on these computers\. Parseh brings them up to date when it opens and when you tap Sync now\.$/.test(dv.why) &&
    !/never call it/.test(dv.all), 'H2: Your computers says what sync does for the person, and no longer how it calls', {h: dv.h, why: dv.why});
  await shot('settings-devices');
  await openSection('jobs');
  check(await dev.page.evaluate(() => document.querySelector('#as-jobs h2').textContent) === 'Work sent to a computer', 'H2: the jobs section is headed "Work sent to a computer"');
  await shot('settings-jobs');
  await openSection('about');
  const ab = await dev.page.evaluate(() => document.querySelector('#as-about .as-body').textContent);
  check(/In a test window that stands in for the Android app \(the launcher\)/.test(ab) && !/the app launcher/.test(ab), 'H2: About says "In a test window that stands in for the Android app (the launcher)", never "the app launcher" bare', ab.replace(/\s+/g, ' '));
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
  check(rd.n >= 11 && rd.folded && rd.otherClosed && rd.hidden && rd.rows.length === rd.mine.length, 'H3: every language is one folded row, the others under "Other languages", closed', rd);
  const fa = rd.rows.find(r => /Persian/.test(r)) || '';
  // "n of N": N is the reading helps the server lists for Persian (five in a0.8.5, six with a0.8.7's own dictionary),
  // read from the card's own rows, never pinned
  const of = fa.match(/Persian (\d+) of (\d+) · .*\d+ MB/);
  check(rd.mine.includes('fa') && !!of && +of[2] === rd.faItems && +of[1] <= +of[2] && !/unknown/.test(fa), 'H3: this device\'s languages first, Persian among them, its row "Persian · n of N · … MB", N its helps (a size where one is known)', fa + ' | helps listed ' + rd.faItems + ' | mine ' + rd.mine.join(','));
  // review mend P11: a language whose own name is its English one is named once ("English", not "English · English")
  const twice = await dev.page.evaluate(() => [...document.querySelectorAll('#as-reading .as-langname')].map(n => n.textContent.trim())
    .filter(t => { const [a, b] = t.split(' · '); return b !== undefined && a.trim().toLowerCase() === b.trim().toLowerCase(); }));
  check(twice.length === 0, 'P11: no language named twice in a row ("English · English")', twice);
  await shot('settings-reading');
  await tap('[data-lang-card="fa"] > summary');
  await soon(dev.page, () => document.querySelector('[data-lang-card="fa"]').open, null, 'the row Persian unfolded');
  const opened = await dev.page.evaluate(() => {
    const g = document.querySelector('[data-item="dict:fa"] [data-get]');
    return !!g && g.checkVisibility() && document.querySelector('[data-lang-card="fa"]').open;
  });
  check(opened, 'H3: a tap on the row unfolds its downloads, each with its Get');
  const small = await dev.page.evaluate(SMALL);
  check(small.length === 0, 'H3: every tap area in the unfolded Reading help at least 48 px', small);
  await shot('settings-reading-open');
  dev.setFree(16e9);
}

/* ================================================================ your prompts */
async function prompts() {
  await dev.turn('phone');
  const made = await api('/settings/api/prompts/save', {surface: 'studio-doc', name: 'My lesson prompt', kind: 'added',
                                                         text: 'Write a short lesson with five new words.'});
  check(made.status === 200, 'a prompt of mine made (the API)', made.body);
  const id = made.body.prompt.id;
  await openSection('prompts');
  const n0 = dev.calls.length;
  await tap(`[data-prompt="${id}"] [data-share]`);
  await saidIn('prompts', /share sheet/, 'the prompt handed to the share sheet');
  const share = dev.calls.slice(n0).find(c => c.method === 'share');
  const file = share && JSON.parse(share.answer || '{}').path;
  let json = null;
  try { json = JSON.parse(await Deno.readTextFile(file)); } catch (_) {}
  check(!!json && JSON.stringify(json).includes('five new words'), 'Share hands the prompt\'s file to ParsehApp.share', String(file));
  await tap(`[data-prompt="${id}"] [data-delete]`);
  await tapText(sheetSel, 'Delete');
  await soon(dev.page, id => !document.querySelector(`[data-prompt="${id}"]`), id, 'the prompt gone from the list');
  const gone = (await api('/settings/api/prompts/state', {})).body.prompts.every(p => p.name !== 'My lesson prompt');
  check(gone, 'Delete asks, then the prompt is gone');
  dev.queueFiles([file]);
  await tap('[data-import]');
  await saidIn('prompts', /is here/, 'the prompt brought in');
  const back = (await api('/settings/api/prompts/state', {})).body.prompts.some(p => p.name === 'My lesson prompt');
  check(back, '"Bring one in" through ParsehApp.pickFile brings it back');
}

/* ================================================================ the suite's own proof */
async function brokenRuns() {
  // a file of the product served broken while `ask` asks the suite's own question of it -> its {ok, seen}
  const broken = async (name, from, to, ask) => {
    const good = await Deno.readTextFile(new URL('../lib/' + name, import.meta.url)), bad = good.replace(from, to);
    if (bad === good) throw Error('the proof changes nothing in lib/' + name + ': ' + from + ' is not in it');
    await dev.page.route('**/lib/' + name, r => r.fulfill({status: 200, contentType: 'application/javascript', body: bad}));
    try { return await ask(); } finally { await dev.page.unroute('**/lib/' + name); }
  };
  const errs = dev.page.errors.length;
  await dev.turn('phone');
  // the bridge without freeSpace: the refusal must not happen
  const why = () => { const from = dev.page.errors.length;
    return until(async () => dev.page.errors.slice(from).some(e => /freeSpace/.test(e)) || await dev.page.evaluate(() => !!document.querySelector('.dk-sheet.dk-in [data-room]')),
      'the sheet of the download, or the page\'s error about freeSpace', {show: () => dev.page.errors.slice(from).join(' | ')}); };
  const free = await broken('appbridge.js', 'freeSpace: function () {', 'freeSpaceGone: function () {', () => refusal(why));
  // the kit's back that does not return from the section to the list
  const back = await broken('devkit.js', 'o.backToA !== false', 'false', async () => { await sectionByRow('backups'); return backFrom('phone', 'backups'); });
  // the list's line from the server's free number, as before review lane I: H1 must fail
  const line = await broken('appsettings.js', 'B.freeSpace()]', "getJ('/m/settings/api/free').then(function (j) { return j.free; })]", freeLine);
  dev.setFree(16e9);
  await dev.open('/m/settings/');                 // the whole files again, and the broken ones' last page left
  await listReady();
  dev.page.errors.splice(errs);                   // the errors the broken files throw are not the suite's
  check(!free.ok, 'the suite catches a bridge without freeSpace (the refusal check fails)', free.seen);
  check(!back.ok, 'the suite catches a kit whose back does not return to the list', back.seen);
  check(!line.ok, 'the suite catches the list\'s free number taken from the server beside the bridge\'s (H1)', line.seen);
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

/* ================================================================ one answer lost on the way (a0.8.8) */
/* what these pages follow -- the start's walk of the shelves, a count, a download -- goes on, so one answer that does not
   come is asked for again and the end is said, with no reload.  The server's own answers, made to say "under way" for the
   first two questions. */
async function lostAnswers() {
  await dev.turn('phone');
  const p = dev.page, errs = p.errors.length;
  async function one(name, {url, busy, over, when, open, ended, says}) {
    for (const how of WAYS) {
      let n = 0;
      const answer = async route => {
        const r = await route.fetch(), j = await r.json();
        (++n <= 2 ? busy : over)(j, n);
        await route.fulfill({response: r, json: j});
      };
      await p.route(url, answer);
      const l = await lose(p, url, how, {when: when || (() => n >= 1)});
      await open();
      await until(() => l.lost, `${name}: ${named(how)}`);
      const ok = await until(ended, name, {ms: 15000}).then(() => true, () => false);
      check(ok, `${name}: ${named(how)}, and it is followed to its end all the same`, ok ? undefined : await says());
      if (!ok) {
        await p.reload();
        console.log('      a reload ' + (await until(ended, name, {ms: 10000}).then(() => 'mends', () => 'does not mend') + ' it'));
      }
      await l.off();
      await p.unroute(url, answer);
    }
  }
  const text = sel => p.locator(sel).first().textContent().then(t => t.replace(/\s+/g, ' ').trim(), () => '');
  const summary = '**/m/settings/api/summary';
  const walking = j => { j.pending = true; j.backup = {...j.backup, said: 'the walk is not over', warn: false}; };
  const walked = j => { j.pending = false; j.backup = {...j.backup, said: 'the walk is over', warn: true}; };
  // the hub's page as the server writes it while that walk goes on (lib/appsettings.py hub_door)
  const hub = async route => {
    const r = await route.fetch();
    await route.fulfill({response: r, body: (await r.text()).replace(/<span class="tag[^>]*data-settings-backup.*?<\/span>/, '').replace(/(app-settings-door[\s\S]*?<div class="m-tags">)/,
      '$1<span class="tag" data-settings-backup data-settings-backup-pending data-count-placeholder="No backup yet" aria-hidden="true"></span>')});
  };
  await p.route(dev.base + '/', hub);
  await one('the hub\'s backup reminder', {url: summary, busy: walking, over: walked, open: () => dev.open('/'),
    ended: async () => await text('.app-settings-door [data-settings-backup]') === 'the walk is over', says: () => text('.app-settings-door')});
  await p.unroute(dev.base + '/', hub);
  await one('the list of Settings, its line about the backup', {url: summary, busy: walking, over: walked, open: () => dev.open('/m/settings/'),
    ended: async () => await text('[data-said=backups]') === 'the walk is over', says: () => text('[data-said=backups]')});
  const count = (state, more) => j => { if (j.count) j.count = {code: j.count.code, gloss: j.count.gloss, what: 'What it is.', about: '', can: true, ...more,
                                                              task: state && {state, line: 'Counting', done: 3, total: 10}}; };
  const row = '[data-gc="fa-en"]';
  await one('the count of the meanings', {url: '**/lookup/api/countstate', busy: count('running'), over: count(null, {done: {when: 'today'}}),
    open: async () => { await openSection('reading'); }, ended: async () => /counted on today/.test(await text(row)), says: () => text(row)});
  // sent to a computer from this device: the first look after the press is the one lost.  What the computer says goes by
  // the press, never by how many questions came before it: the page may ask its row twice while it opens
  let asked = -1;                              // how often it was asked since the press; -1: not pressed yet
  const sent = j => { if (j.count) j.count = {code: j.count.code, gloss: j.count.gloss, what: 'What it is.', device: true, sends: [{id: 'x'}],
    sent: asked < 0 ? null : {state: asked++ ? 'done' : 'taken', say: 'counting', taken_by_name: 'Desk', result: {words: 12}}}; };
  const taken = r => { asked = 0; return r.fulfill({status: 202, contentType: 'application/json', body: '{"ok": true, "lent": true, "job": {"id": "x"}}'}); };
  await p.route('**/lookup/api/count', taken);
  await one('the count sent to a computer, its first look', {url: '**/lookup/api/countstate', busy: sent, over: sent, when: () => asked === 0,
    open: async () => { asked = -1; await openSection('reading'); await p.locator(row + ' [data-gc-do="send"]').first().evaluate(b => b.click()); },
    ended: async () => /counted on Desk/.test(await text(row)), says: () => text(row)});
  await p.unroute('**/lookup/api/count', taken);
  const job = state => j => { j.jobs = {...j.jobs, dict: state ? {it: {state, running: true, line: 'fetching', done: 3, total: 10}} : {}}; };
  const dict = '[data-item="dict:it"]';
  await one('a download of Reading help', {url: '**/lookup/api/status', busy: job('running'), over: job(''),
    open: () => openSection('reading'), ended: async () => { const t = await text(dict); return t && !/fetching|Stop/.test(t); }, says: () => text(dict)});
  p.errors.splice(errs);                      // the answers lost are this step's own
}

// ONLY=pairing,backups runs just those steps (while working on one): the log says that it is not the suite
const ONLY = (Deno.env.get('ONLY') || '').split(',').filter(Boolean);
const STEPS = [['hub', hubAndShelves], ['pairing', pairing], ['questions', questions], ['draft', pairDraft], ['forms', forms], ['keyboard', keyboard],
  ['backups', backups], ['words', words], ['versions', aboutVersions], ['reading', reading], ['prompts', prompts], ['lost', lostAnswers], ['broken', brokenRuns]];
try {
  for (const name of ONLY) if (!STEPS.some(s => s[0] === name)) throw Error('ONLY names no step of this suite: ' + name + ' (' + STEPS.map(s => s[0]).join(', ') + ')');
  if (ONLY.length) console.log('A PART OF THE SUITE, not the suite: ONLY=' + ONLY.join(','));
  for (const [name, run] of STEPS) {
    if (ONLY.length && !ONLY.includes(name)) continue;
    const t0 = Date.now();
    await run();
    console.log(`  (${name}: ${Math.round((Date.now() - t0) / 1000)} s)`);
  }
  await index();
} catch (e) {
  failed('the suite stopped: ' + (e.stack || e));
} finally {
  const errs = dev.page.errors;
  check(errs.length === 0, 'no error on any page', errs);
  await dev.close();
}
done();
