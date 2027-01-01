// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DEVICE'S OWN SETTINGS (/m/settings/, lib/appsettings.js), the hub's door to them and the shelves' Add: what is paired and
   how, what sync settled, what a download costs and whether it fits, a count and a download followed to their end though one
   answer is lost.  Finger sizes, sideways scroll and names in every form: the tests/app_*.mjs suites; Back: app-back.mjs. */
import { page } from '../stage.mjs';

const S = '/m/settings/', flat = s => (s || '').replace(/\s+/g, ' ').trim();
const said = (t, id) => t.text(`#as-${id} .as-said`).then(flat);
const button = (t, scope, starts) => t.see(([scope, starts]) => { for (const o of document.querySelectorAll('[data-that]')) o.removeAttribute('data-that');
  const b = [...document.querySelectorAll(scope + ' button, ' + scope + ' a')].filter(e => e.getClientRects().length && e.textContent.trim().startsWith(starts)).pop(); if (b) b.setAttribute('data-that', ''); return !!b; }, [scope, starts]);
const press = async (t, scope, starts) => { t.ok(await button(t, scope, starts), `"${starts}" is there to be pressed`); await t.press('[data-that]'); };
const SHEET = '.dk-sheet.dk-in';

/* ================================================================ the hub's door */
page('the hub: a backup is owed', {scene: 'app/the walk of the shelves', form: 'phone', open: true}, async t => {
  const doors = () => t.see(() => [...document.querySelectorAll('.hub-mobile .m-door')].map(e => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height].map(Math.round).join(); }));
  const tag = () => t.see(() => { const e = document.querySelector('.app-settings-door [data-settings-backup]'); return [e.textContent, e.classList.contains('app-warn'), getComputedStyle(e).borderTopColor]; });
  const before = await doors();
  t.eq((await tag())[0], '', 'while the shelves are still walked nothing is said of a backup');
  await t.later('the walk is over');
  await t.move(5000);
  t.eq(await tag(), ['No backup yet of what you made here', true, 'rgb(183, 121, 31)'], 'then the door says one is owed, in amber');
  t.eq(await doors(), before, 'and no door moves or grows when it comes');
  t.eq(await t.see(() => document.querySelector('.hub-mobile .m-more-doors').firstElementChild.matches('a.app-settings-door')), true, 'Settings is the first of the lower doors');
  await t.press('a.app-settings-door');
  t.eq(await t.see(() => location.pathname), S, 'and opens Settings');
});
for (const lose of ['before', 'after']) page(`the walk's end is heard though an answer is lost ${lose === 'before' ? 'on the way there' : 'on the way back'}`, {scene: 'app/the walk of the shelves', form: 'phone', refusals: [/api\/summary/]}, async t => {
  for (const [at, sel, name] of [['/', '.app-settings-door [data-settings-backup]', 'the hub'], [S, '[data-said=backups]', 'the list of Settings']]) {
    await t.later('another start');
    const h = t.holdAnswer(/GET \/m\/settings\/api\/summary/, {lose});
    await t.open(at);
    await h.go();
    await t.later('the walk is over');
    await t.move(15000);
    t.ok(h.seen > 0, `${name}: the answer was lost`);
    t.eq(flat(await t.text(sel)), 'No backup yet of what you made here', `${name}: it asks again and says it`);
  }
});

/* ================================================================ the shelves: one head, one Add */
const SHELVES = [['/m/books/', '/m/books/add/', 'Books', 'a book'], ['/m/videos/', '/m/videos/add/', 'Videos', 'a video'], ['/studio/', '/m/docs/add/', 'Documents', 'a document'], ['/exercises/', '/m/decks/add/', 'Exercises', 'a deck']];
page('every shelf has the same head and its Add', {scene: 'app/settings', form: 'phone'}, async t => {
  for (const form of ['phone', 'tablet']) {
    await t.turn(form);
    const faces = [];
    for (const [shelf, to, title, what] of SHELVES) {
      await t.open(shelf);
      const m = await t.see(title => {
        const vis = e => !!e && e.getClientRects().length > 0, q = s => document.querySelector(s), h = q('.dk-shelfhead'), T = h && h.querySelector('.dk-shelfhead-title'), cs = T && getComputedStyle(T);
        const fab = q('.dk-fab'), side = h && h.querySelector('.dk-shelfhead-add'), row = h && h.querySelector('.dk-chips'), chips = row ? [...row.querySelectorAll('.chip')] : [], r = vis(fab) && fab.getBoundingClientRect();
        return {title: T && T.tagName + ' ' + T.textContent.trim(), said: [...document.querySelectorAll('main h1')].filter(e => vis(e) && e.textContent.trim() === title).length, face: cs && [cs.fontFamily, cs.fontWeight, cs.fontSize].join(),
          fab: r && [fab.textContent.trim(), fab.getAttribute('aria-label'), fab.getAttribute('href')], low: r && r.height >= 55 && r.bottom > innerHeight * .85 && r.right > innerWidth * .6 && r.right <= innerWidth,
          side: vis(side) && [side.textContent.trim(), side.getAttribute('href'), side.parentNode === T.parentNode],
          chips: [chips.length >= 2, new Set(chips.map(c => Math.round(c.getBoundingClientRect().top))).size, chips.every(c => c.getBoundingClientRect().height >= 47.5), row && getComputedStyle(row).overflowX]};
      }, title);
      const at = `${form}, ${title}`;
      t.eq([m.title, m.said], ['H1 ' + title, 1], `${at}: its title, once`);
      faces.push(m.face);
      t.eq(m.chips, [true, 1, true, 'auto'], `${at}: the chips are one row that scrolls sideways, each for a finger`);
      if (form === 'phone') t.eq([m.fab, m.low, m.side], [['+ Add', 'Add ' + what, to], true, false], `${at}: "+ Add" floats low at the right, named, to its page`);
      else t.eq([m.side, m.fab], [['+ Add ' + what, to, true], false], `${at}: "+ Add ${what}" stands beside the title, and none floats`);
    }
    t.eq(new Set(faces).size, 1, `${form}: the four titles in one face and size`, faces);
  }
  await t.turn('tablet-sideways'); await t.open('/m/books/');
  const groups = await t.see(() => [...document.querySelectorAll('.app-group')].filter(g => !g.hidden).map(g => Math.round(g.getBoundingClientRect().top)));
  t.ok(groups.length > 3 && new Set(groups).size < groups.length, 'on a tablet held sideways the languages of the books stand side by side', groups);
});
page('the documents: 🔍 opens the search', {scene: 'app/settings', form: 'phone'}, async t => {
  for (const form of ['phone', 'tablet-sideways']) {
    await t.turn(form); await t.open('/studio/');
    const rows = () => Promise.all(['#search', 'label.app-libswitch', '#sort'].map(s => t.shown(s))), titles = () => t.texts('#cards .card h3');
    t.eq(await rows(), [false, false, false], `${form}: no row of search stands before the list`);
    const dates = await t.texts('#cards .card .dates');
    t.eq([dates.length > 0, dates.filter(d => !/^changed (just now|\d+ min ago|\d+ h ago|yesterday|\d+ days ago|on .+)$/.test(flat(d)))], [true, []], `${form}: each card says one date, in words`);
    const all = await titles();
    await t.press('#app-libfind');
    t.eq([await rows(), await t.see(() => [document.querySelector('#app-libfind').getAttribute('aria-expanded'), document.activeElement.id, document.querySelector('#intext').getAttribute('role')])], [[true, true, true], ['true', 'search', 'switch']],
      `${form}: the field, "in the text too" and the order, the letters going into the field`);
    const y = await t.see(() => ['#search', 'label.app-libswitch', '#sort'].map(s => document.querySelector(s).getBoundingClientRect()).map(r => [Math.round(r.top), r.height >= 47.5]));
    t.ok(y[0][0] < y[1][0] && y[1][0] < y[2][0] && y[1][1] && y[2][1], `${form}: one under the other, each for a finger`, y);
    const word = all[0].trim().split(' ').find(x => x.length > 3);
    await t.type('#search', word); await t.move(1000);
    const found = await titles();
    t.ok(found.length > 0 && found.length < all.length, `${form}: it searches`, {word, found}); t.eq(found.filter(x => !x.toLowerCase().includes(word.toLowerCase())), [], `${form}: and shows only what has the word`);
    await t.fill('#search', ''); await t.move(1000);
    t.eq((await titles()).length, all.length, `${form}: emptied, every document is back`);
  }
});

/* ================================================================ Your computers */
page('pairing by what the computer shows, pasted', {scene: 'app/settings', form: 'phone', refusals: [/pair-enter/]}, async t => {
  await t.open(S + 'devices/');
  t.eq(await t.count('[data-background]'), 0, 'with no computer, nothing is asked about syncing in the background');
  await t.see(() => { window.__wants = []; addEventListener('parseh:wants-notifications', e => window.__wants.push(e.detail)); });
  await t.press('[data-paste]');
  t.has(await t.text(SHEET), 'What your computer shows begins parseh-pair:', 'it asks for what the computer shows');
  await t.fill(SHEET + ' input', 'K7QM2X'); await press(t, SHEET, 'Next');
  t.eq(await said(t, 'devices'), 'That is not a pairing code: it begins parseh-pair:', 'something else is refused, and why');
  await t.press('[data-paste]'); await t.fill(SHEET + ' input', '  ' + t.notes.payload + ' '); await press(t, SHEET, 'Next');
  const asks = flat(await t.text(SHEET));
  t.ok(/Pair with the Parseh at 10\.0\.0\.9:7654\?/.test(asks) && /Fingerprint/.test(asks), 'it says with whom, and asks', asks);
  t.eq((await t.later('who was called')).calls, [], 'and has called nobody yet');
  await press(t, SHEET, 'Pair');
  const {calls, partners} = await t.later('who was called');
  t.eq(calls.map(c => c.at), ['10.0.0.9:7654', '192.168.1.40:7654'], 'each address of the computer is tried in turn');
  t.eq([calls[1].name, calls[1].port], ['Smart phone', 0], 'the device gives the name the app gave it, and no address: it never listens');
  t.eq([partners, await said(t, 'devices')], [['Study desk'], 'Paired with Study desk.'], 'paired, and it says so');
  t.eq([await t.count('[data-partner]'), await t.count('[data-background] input[value="hourly-wifi"]')], [1, 1], 'the computer is in the list, and syncing in the background can be chosen');
  const wants = (await t.see(() => window.__wants)).filter(w => w.reason === 'pairing');
  t.ok(wants.length === 1 && /notification/.test(wants[0].text) && wants[0].why === wants[0].text, 'the app is told that notifications begin to matter, with the sentence that says why', wants);
});
page('pairing by the code typed', {scene: 'app/settings', form: 'phone', refusals: [/pair-enter/]}, async t => {
  const read = () => t.see(() => ['code', 'address', 'fp'].map(k => document.querySelector(`.dk-sheet.dk-in [data-${k}]`).value));
  await t.open(S + 'devices/');
  await t.press('[data-type]');
  await t.fill(SHEET + ' [data-code]', 'wrong1'); await t.fill(SHEET + ' [data-address]', '192.168.1.40:7654');
  await press(t, SHEET, 'Pair');
  t.eq(await said(t, 'devices'), 'That is not the code this computer shows.', 'a wrong code is refused in the computer’s own words');
  await t.fill(SHEET + ' [data-code]', 'k7qm2x'); await t.fill(SHEET + ' [data-fp]', 'ab12'); await t.move(3000);
  await t.reload(); await t.press('[data-type]');
  t.eq(await read(), ['k7qm2x', '192.168.1.40:7654', 'ab12'], 'what was typed is there again after the app was closed');
  await t.fill(SHEET + ' [data-fp]', '');
  await press(t, SHEET, 'Pair');
  t.eq([(await t.later('who was called')).partners, await said(t, 'devices')], [['Study desk'], 'Paired with Study desk.'], 'the code in small letters pairs');
  await t.press('[data-type]');
  t.eq(await read(), ['', '', ''], 'and what was typed is kept no longer');
});
for (const form of ['phone', 'phone-sideways', 'tablet-sideways']) page(`${form}: the keyboard over "Type its code"`, {scene: 'app/settings', form}, async t => {
  await t.open(S + 'devices/'); await t.press('[data-type]'); await t.press(SHEET + ' [data-code]');
  const was = await t.see(() => document.documentElement.dataset.form);
  await t.keyboard(true);
  const m = await t.see(() => { const f = document.querySelector('.dk-sheet.dk-in [data-code]'), r = f.getBoundingClientRect(), v = visualViewport; return {form: document.documentElement.dataset.form, kb: document.documentElement.dataset.keyboard, focus: document.activeElement === f, inView: r.top >= -1 && r.bottom <= v.offsetTop + v.height + 1}; });
  t.eq(m, {form: was, kb: 'up', focus: true, inView: true}, `${form}: the page keeps its form and the field stays in view`);
});
page('what sync settled', {scene: 'app/settings', form: 'phone'}, async t => {
  await t.open(S + 'devices/');
  t.eq(await t.count('[data-settled-card]'), 0, 'nothing settled, nothing said');
  await t.later('sync settled a document'); await t.reload();
  t.eq(flat(await t.text('[data-settled-card] .as-settled-line')), 'Notes from the train was changed here and on Study desk. The change on Study desk is newer, so it replaced this device’s, which is kept for a day.', 'one line says what happened');
  t.ok(!/question|which (one|version) do you/i.test(await t.text('#as-devices')), 'nothing is asked');
  await t.turn('tablet'); t.eq(await t.sideways(), 0, 'nor does it widen a tablet');
  await t.press('[data-settled-drop]');
  t.eq(await t.count('[data-settled-card]'), 0, 'Dismiss takes it away');
});

/* ================================================================ the list and the sections, in words */
page('the list, and what its sections are called', {scene: 'app/settings', form: 'phone'}, async t => {
  t.app.free = 17.2e9;
  await t.open(S);
  const names = await t.texts('.as-row .as-rname'), at = k => t.text(`[data-said=${k}]`).then(flat);
  t.eq(names.slice(0, 2).map(flat), ['Your computers', 'Work sent to a computer'], 'the first two are named by what they are for');
  t.ok(/^\S+ (KB|MB|GB) here · 17\.2 GB free$/.test(await at('holds')), 'the room said is the device’s, as the app gives it', await at('holds'));
  t.ok(/· in a test window$/.test(await at('about')), 'where Parseh runs', await at('about'));
  for (const [form, two] of [['phone', false], ['phone-sideways', false], ['split', false], ['tablet', true], ['tablet-sideways', true]]) {
    await t.turn(form); t.eq(await t.see(() => document.querySelector('#as-panes').classList.contains('dk-two')), two, `${form}: the list ${two ? 'stands beside the section' : 'has the screen to itself'}`);
  }
  await t.turn('phone');
  await t.open(S + 'holds/');
  t.eq((flat(await t.text('#as-holds .as-body')).match(/\S+ GB free/g) || []), ['17.2 GB free'], 'What this device holds says the same room, once');
  await t.later('paired');
  await t.open(S + 'devices/');
  t.eq([flat(await t.text('#as-devices h2')), flat(await t.text('#as-devices [data-sync-why]'))], ['Your computers', 'Your books, videos, documents and decks stay the same here and on these computers. Parseh brings them up to date when it opens and when you tap Sync now.'], 'Your computers says what sync does for a person');
  await t.open(S + 'jobs/'); t.eq(flat(await t.text('#as-jobs h2')), 'Work sent to a computer', 'and so is the section of the jobs headed');
});
for (const [version, short, long] of [['launcher', 'in a test window', 'In a test window that stands in for the Android app (the launcher)'], ['a0.7.1 (1)', 'the Android app a0.7.1 (1)', 'a0.7.1 (1)'], ['', 'in this browser', 'In this browser']])
  page(`About, ${version || 'with no app'}`, {scene: 'app/settings', form: 'phone'}, async t => {
    await t.page.addInitScript(v => { let shell; const put = x => { shell = v ? {...x, version: () => v} : undefined; }; put(window.ParsehApp); Object.defineProperty(window, 'ParsehApp', {configurable: true, get: () => shell, set: put}); }, version);
    await t.open(S);
    t.ok(flat(await t.text('[data-said=about]')).endsWith(short), 'the list says where Parseh runs', await t.text('[data-said=about]'));
    await t.press('[data-go=about]');
    t.eq(flat(await t.text('#as-about [data-appver]')), long, 'and About says it whole');
  });

/* ================================================================ Reading help */
page('Reading help: one row a language', {scene: 'app/settings', form: 'phone'}, async t => {
  await t.open(S + 'reading/');
  const r = await t.see(() => { const all = [...document.querySelectorAll('#as-reading [data-lang-card]')], mine = [...document.querySelectorAll('#as-reading [data-mine] [data-lang-card]')];
    return {n: all.length, open: all.filter(c => c.tagName !== 'DETAILS' || c.open).length, mine: mine.map(c => c.dataset.langCard), other: document.querySelector('#as-reading [data-other]').open, get: document.querySelector('[data-item="dict:fa"] [data-get]').checkVisibility(),
      fa: document.querySelector('[data-lang-card="fa"] summary').innerText.replace(/\s+/g, ' ').trim(), items: document.querySelectorAll('[data-lang-card="fa"] [data-item]').length,
      twice: all.map(c => c.querySelector('.as-langname').textContent.trim()).filter(x => { const [a, b] = x.split(' · '); return b !== undefined && a.trim().toLowerCase() === b.trim().toLowerCase(); })}; });
  t.eq([r.n >= 11, r.open, r.other, r.get], [true, 0, false, false], 'every language is one folded row, the ones not learned under "Other languages", closed', r);
  t.has(r.mine, 'fa', 'the languages of what is here come first');
  const of = /Persian (\d+) of (\d+) · .*\d+ MB/.exec(r.fa);
  t.ok(of && +of[2] === r.items && +of[1] <= +of[2] && !/unknown/.test(r.fa), 'Persian’s row says how many of its helps are here and their size', r);
  t.eq(r.twice, [], 'no language is named twice in its row');
  await t.press('[data-lang-card="fa"] > summary');
  t.eq([await t.see(() => document.querySelector('[data-item="dict:fa"] [data-get]').checkVisibility()), await t.small()], [true, []], 'a tap unfolds its downloads, each for a finger');
});
for (const lose of ['before', 'after']) page(`a count is followed though an answer is lost ${lose === 'before' ? 'on the way there' : 'on the way back'}`, {scene: 'app/a count', form: 'phone', refusals: [/countstate/, /__jobs\/state/]}, async t => {
  const row = '[data-gc="fa-en"]', count = () => t.text(row).then(flat);
  await t.open(S + 'reading/'); await t.press('[data-lang-card="fa"] > summary');
  t.has(await count(), 'Counting · 30 %', 'how far the count is');
  let h = t.holdAnswer(/POST \/lookup\/api\/countstate/, {lose}); await t.move(5000); await h.go(); h.open = false;
  await t.later('the count is over'); await t.move(15000);
  t.ok(h.seen > 0 && /counted on today/.test(await count()), 'its end is said', await count());
  await t.later('it is to be sent'); await t.reload(); await t.see(() => { document.querySelector('[data-lang-card="fa"]').open = true; });
  h = t.holdAnswer(/POST \/lookup\/api\/countstate/, {lose});
  await t.press(row + ' [data-gc-do="send"]'); await h.go(); h.open = false;
  await t.later('the count is over'); await t.move(15000);
  t.ok(h.seen > 0 && /counted on Study desk/.test(await count()), 'sent to a computer, its end is said too', await count());
});

/* ================================================================ Your prompts, on the device */
/* ================================================================ a backup brought in */
page('a backup of everything, loaded', {scene: 'app/settings', form: 'phone', open: true}, async t => {
  await t.later('a draft is typed');
  const zip = await t.see(() => fetch('/settings/api/backups/everything').then(r => r.arrayBuffer()).then(b => { let s = ''; const u = new Uint8Array(b); for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(s); }));
  const docs = async () => (await t.get('/studio/api/docs')).docs.length, all = await docs();
  await t.see(() => fetch('/studio/api/docs').then(r => r.json()).then(j => fetch('/studio/api/docs/' + j.docs[0].id, {method: 'DELETE'})).then(r => r.status));
  t.eq(await docs(), all - 1, 'a document is deleted');
  await t.open(S + 'backups/');
  t.app.files.push({name: 'parseh-everything.zip', type: 'application/zip', data: zip});
  await t.press('[data-load="everything"]');
  t.ok(new RegExp(all + ' documents').test(await t.text(SHEET + ' [data-holds]')) && await docs() === all - 1, 'it says what the backup holds before anything is loaded', await t.text(SHEET + ' [data-holds]'));
  t.has(await t.text(SHEET + ' [data-holds]'), 'the drafts', 'what was being typed among it');
  await t.later('the draft is gone');
  await press(t, SHEET, 'Load ·'); await t.move(5000);
  t.has(await said(t, 'backups'), 'The backup is loaded', 'and says when it is loaded');
  t.eq(await t.later('the draft'), 'being typed', 'and the draft is back');
  t.eq(await docs(), all, 'the document is back');
});
