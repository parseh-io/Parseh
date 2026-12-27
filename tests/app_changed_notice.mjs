// SPDX-License-Identifier: GPL-3.0-or-later
/* "CHANGED ON <PARTNER>" ON A DEVICE (a0.7.1, fix D; docs/app-ui.md, 3C's, 3D's and 3E's notice; lib/syncpage.js,
   lib/unitchanges.py): the launcher's device PAIRED WITH A REAL PARTNER (a computer, tests/app_device.py partner), by
   touch, the device's limits on.

     CHROME_BIN=… PARSEH_PYTHON=… flock ~/.cache/parseh-suite.lock deno run --allow-all tests/app_changed_notice.mjs

   The device makes a studio document, syncs, and so the partner holds it and the seeded deck too.  Then, for real:
     * THE EDITOR (3D): text typed in the device's editor (a draft on the server), the editor left; the partner
       changes the document on its disk; sync; the editor opened again: the draft is back AND the page says "This
       document was changed on <partner>. Your changes not yet saved are kept."; Look at theirs: the page reloads on
       the partner's text, the draft put aside and said so; Bring mine back: the draft back in the text, the notice
       gone;
     * THE DECK (3C): an exercise half written (a draft) and closed; the partner changes an exercise of the deck on its
       disk; sync while the deck page is open; on the next look (a resume) the page says the deck was changed on
       <partner>, the changes kept; Reload: the partner's exercise on the page, the half-written card still there;
     * with no draft, the same change says "Reload to see it" and offers no Look at theirs;
     * the notice's targets are 48 px, no sideways scroll.
   With the app mode off nothing of it runs (lib/syncpage.js starts it behind APP): devices_page.mjs, mobile_mode.mjs.
   The video and the book are app_media_edit.mjs's (E3_ONLY=changed). */
import { startDevice } from './lib/applaunch.mjs';
import { until, onPage, still, check, done, sleep } from './lib/check.mjs';

// the suite's soft check, its name first as it always was: the toolbox's check (a failure counted, the suite goes on)
const expect = (name, ok, detail = '') => { check(!!ok, name, detail && !ok ? String(detail).slice(0, 500) : undefined); return !!ok; };
const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true});
const p = dev.page;
const D = dev.run + '/device', Pt = dev.run + '/partner';
const flags = {};
p.on('pageerror', e => { if (!flags.stack) { flags.stack = e.stack; console.log('  PAGEERROR ' + String(e.stack).slice(0, 600)); } });

async function get(path) {
  const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, json: j, text: t};
}
async function send(method, path, body) {
  const r = await fetch(dev.base + path, {method, headers: {Cookie: 'parseh_app_key=' + dev.key, 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)});
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, json: j};
}
async function rect(sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, sel);
}
// two frames: what a tap's handler set going has been drawn by then
const frames = () => p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
// the kit's sheets not in the middle of a slide (getAnimations: their transitions)
const calm = what => onPage(p, () => !document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.target &&
  a.effect.target.closest && a.effect.target.closest('.dk-sheet, .dk-scrim, .exa-sheet, .exa-pickersheet')), null, what + ': the sheets at rest', {ms: 10000});
async function tap(sel, {scroll = true} = {}) {
  if (scroll) await p.evaluate(s => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); }, sel);
  // the target where it stays (scrolled to, its sheet in)
  const r = await still(() => rect(sel), sel + ' standing', {quiet: 100, ms: 10000});
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await frames();
}
// a predicate in the page, waited for: the toolbox's (it throws on its timeout, saying what it last saw)
const waitFor = (fn, arg, ms = 15000, what = '') => onPage(p, fn, arg, what || String(fn).replace(/\s+/g, ' ').slice(0, 100), {ms});
// a draft as the server holds it (lib/devkit.js: written 600 ms after the last change)
const draftHas = (key, text) => until(async () => JSON.stringify((await get('/__drafts/' + encodeURIComponent(key))).json || {}).includes(text),
                                      'the draft ' + key + ' on the server with ' + JSON.stringify(text), {ms: 15000});
// THE PAGE'S LOOK FOR A CHANGE (lib/syncpage.js expect(): the page's drafts, then its `sync-seen:` mark asked of the
// server, and the notice shown or not as that answer comes): to be set up BEFORE what makes the page look (its
// opening, a resume, a reload); it answers once the mark's answer is in and the notice, if any, drawn and standing
const looks = () => {
  const got = p.waitForResponse(r => r.request().method() === 'GET' && decodeURIComponent(r.url()).includes('/__drafts/sync-seen:'), {timeout: 30000});
  got.catch(() => {});   // read below; the notice may come without it
  // or the notice is up already: the page looks every 20 s by itself too, and with its notice shown it asks no more
  // (a notice up before this, on the page about to be left, is marked and does not count)
  p.evaluate(() => document.querySelectorAll('[data-sync-changed]').forEach(e => e.setAttribute('data-cn-before', '1'))).catch(() => {});
  const shown = onPage(p, () => !!document.querySelector('[data-sync-changed]:not([data-cn-before])'), null, 'the page’s look or its notice', {ms: 30000});
  shown.catch(() => {});
  return async () => { const r = await Promise.any([got, shown.then(() => null)]); if (r) await r.finished(); await frames();
                       return await still(noticeText, 'the notice after the page’s look', {quiet: 300, ms: 10000}); };
};
async function filesUnder(dir, test) {
  const out = [];
  async function walk(d, depth) {
    if (depth > 6) return;
    try { for await (const e of Deno.readDir(d)) { const q = d + '/' + e.name; if (e.isDirectory) await walk(q, depth + 1); else if (test(q)) out.push(q); } } catch (_) {}
  }
  await walk(dir, 0);
  return out;
}
// the notice's own targets
async function noticeTargets() {
  return await p.evaluate(() => [...document.querySelectorAll('[data-sync-changed] button')].filter(b => b.getClientRects().length)
    .map(b => { const r = b.getBoundingClientRect(); return Math.round(Math.min(r.width, r.height)); }));
}
const noticeText = () => p.evaluate(() => { const b = document.querySelector('[data-sync-changed]'); return b ? b.getAttribute('data-sync-changed') + ': ' + b.textContent : ''; });

let pid = '', pname = '';
async function syncNow() {
  const t0 = Date.now() / 1000;
  await dev.devicePost('/settings/api/devices/sync-now', {});
  return await until(async () => {
    const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
    // a run that STARTED after the ask: a run already going (a change here) is answered by a second one, queued,
    // and the first's pull may have read the partner before what this ask is for
    return s.sent && s.sent.at > t0 && s.started >= t0 && s.state === 'idle' ? s : null;
  }, 'a sync run started after the ask, finished', {ms: 180000, every: 700});
}
// THE PARTNER'S CHANGE ON ITS DISK, SYNCED UNTIL IT IS HERE: the partner logs a change of its disk 2 s after the last
// touch (lib/synclog.py DEBOUNCE); a sync that ran before that brings nothing, so it is asked again until it has
async function syncedUntil(here, what) {
  return await until(async () => { await syncNow(); return await here(); }, what, {ms: 240000, every: 100});
}

try {
  console.log('\n== the device makes a document, pairs, syncs');
  const md = 'title: Changed elsewhere\nlang: en\n\n# Changed elsewhere\n\nA first paragraph written on the device.\n';
  const made = await send('POST', '/studio/api/docs', {markdown: md});
  const DOC = ((made.json || {}).meta || made.json || {}).id;
  expect('a document made on the device', !!DOC, JSON.stringify(made.json).slice(0, 200));
  const paired = await dev.pair();
  expect('paired with the real partner', paired.status === 200, JSON.stringify(paired.body).slice(0, 200));
  const st = (await dev.devicePost('/settings/api/devices/state')).body;
  pid = st.partners[0].id; pname = st.partners[0].name;
  const s1 = await syncNow();
  expect('synced: pulled and sent', s1 && s1.last && s1.last.complete, JSON.stringify(s1).slice(0, 300));
  const pdoc = (await filesUnder(Pt, q => q.endsWith('.md') && q.includes(DOC)))[0];
  expect('the partner holds the document', !!pdoc, Pt);
  const DECK = 'english/everyday-english';
  const pitems = await filesUnder(Pt, q => q.includes('/' + DECK + '/items/') && q.endsWith('.json'));
  expect('the partner holds the deck', pitems.length > 0);

  /* ---------------- THE EDITOR: a draft, the partner's change while the editor was away, reopened */
  console.log('\n== the editor (3D): changed on the partner while away');
  let looked = looks();
  await dev.open('/studio/doc/' + DOC + '/edit');
  await waitFor(() => window.__appEdit && document.querySelector('#src'), null, 20000, 'the editor');
  const said0 = await looked();
  expect('no notice on a page nobody changed', !said0, said0);
  await p.evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await p.keyboard.insertText('MY UNSAVED LINE.\n');
  await p.evaluate(() => document.activeElement.blur());
  await draftHas('editor:/studio/doc/' + DOC, 'MY UNSAVED LINE.');
  await dev.open('/studio/');      // the editor left: its lease let go, its draft kept
  const kept = (await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {};
  expect('the editor’s draft is on the server', JSON.stringify(kept).includes('MY UNSAVED LINE.'), JSON.stringify(kept).slice(0, 200));
  await Deno.writeTextFile(pdoc, (await Deno.readTextFile(pdoc)) + '\nTHEIRS: a line written on the partner.\n');
  const dfile = (await filesUnder(D, q => q.endsWith('.md') && q.includes(DOC)))[0];
  const theirsHere = await syncedUntil(async () => (await Deno.readTextFile(dfile)).includes('THEIRS: a line written on the partner.'),
                                       'the partner’s line in the device’s file').catch(e => (console.log('  ' + e.message), false));
  expect('the partner’s line reached the device’s file', theirsHere);
  looked = looks();
  await dev.open('/studio/doc/' + DOC + '/edit');
  await waitFor(() => window.__appEdit && document.querySelector('#src') && document.querySelector('#src').value.includes('MY UNSAVED LINE.'), null, 20000, 'the draft back');
  await looked();
  // a timeout here is the check's red: the check below says it
  const said = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 15000, 'the notice').catch(() => '');
  expect('reopened: the page says the document was changed on the partner, by name, the changes kept',
        said.includes('This document was changed on ' + pname) && /Your changes not yet saved are kept/.test(said), said + ' / ' + pname);
  expect('…and the draft is in the text', await p.evaluate(() => document.querySelector('#src').value.includes('MY UNSAVED LINE.')));
  const t1 = await noticeTargets();
  expect('the notice’s buttons are 48 px (Reload, Look at theirs, ×)', t1.length === 3 && t1.every(x => x >= 48), JSON.stringify(t1));
  expect('no sideways scroll with the notice', await p.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth + 1));
  await tap('[data-sync-changed] [data-sc=theirs]', {scroll: false});
  await waitFor(() => document.querySelector('[data-sync-changed=aside]') && window.__appEdit, null, 20000, 'theirs');
  // the page reloaded on theirs: its text standing (the editor puts it in as it starts)
  await still(() => p.evaluate(() => (document.querySelector('#src') || {}).value), 'the editor’s text on theirs', {quiet: 300, ms: 10000});
  const theirs = await p.evaluate(() => ({src: document.querySelector('#src').value, bar: document.querySelector('[data-sync-changed]').textContent}));
  expect('Look at theirs: the page on the partner’s text, without mine', theirs.src.includes('THEIRS: a line written on the partner.') && !theirs.src.includes('MY UNSAVED LINE.'), JSON.stringify(theirs).slice(0, 300));
  expect('…and it says mine are kept aside', /kept aside/.test(theirs.bar) && theirs.bar.includes(pname), theirs.bar);
  const asideKept = (await get('/__drafts/' + encodeURIComponent('sync-aside:' + (await p.evaluate(() => ParsehLease.changed().unit))))).json || {};
  expect('…on the server, not lost', JSON.stringify(asideKept).includes('MY UNSAVED LINE.'));
  await p.evaluate(() => { window.__cnBefore = 1; });
  looked = looks();
  await tap('[data-sync-changed] [data-sc=primary]', {scroll: false});
  await waitFor(() => !window.__cnBefore && window.__appEdit && document.querySelector('#src') && document.querySelector('#src').value.includes('MY UNSAVED LINE.'), null, 20000, 'mine back');
  // the reloaded page's own look for a change: once it is answered, no notice
  const said1 = await looked();
  expect('Bring mine back: my text again, and no notice once seen', !said1, said1);

  /* ---------------- THE DECK: a half-written exercise; the partner's change synced while the page is open */
  console.log('\n== the deck (3C): changed on the partner while open');
  looked = looks();
  await dev.open('/exercises/deck/' + DECK + '/');
  await waitFor(() => document.querySelectorAll('#ad-rows').length, null, 15000, 'the deck page');
  // the deck page's first look done (its notice-to-be standing) before anything is written on it
  await looked();
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker');
  await calm('the picker');
  await tap('.exa-tile[data-type="match-translations"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 15000, 'the exercise sheet');
  await calm('the exercise sheet');
  await p.evaluate(() => { const f = document.querySelector('.exa-sheet .ex-form-list textarea'); f.id = 'pair-left'; });
  await tap('#pair-left'); await p.keyboard.insertText('lighthouse');
  await draftHas('exercise:' + DECK + ':new', 'lighthouse');
  await dev.back();
  await waitFor(() => !document.querySelector('.exa-sheet.dk-in'), null, 10000, 'the exercise sheet closed');
  await calm('back');
  const halfway = await still(() => p.evaluate(() => !!document.querySelector('.ad-halfway')), 'the deck after back', {quiet: 300, ms: 10000});
  expect('the exercise half written is kept (the card on the deck)', halfway);
  // the partner changes an exercise of the deck
  const item = pitems[0];
  const it = JSON.parse(await Deno.readTextFile(item));
  const mark = 'PARTNER EDIT ' + Date.now().toString(36);
  if (typeof it.markdown === 'string') it.markdown = it.markdown.replace(/\n?$/, '\n\n' + mark + '\n');
  else it.note = mark;
  await Deno.writeTextFile(item, JSON.stringify(it, null, 1));
  const itemHere = m => async () => (await filesUnder(D, q => q.includes('/' + DECK + '/items/'))).some(q => Deno.readTextFileSync(q).includes(m));
  expect('the partner’s exercise reached the device',
         await syncedUntil(itemHere(mark), 'the partner’s exercise on the device').catch(e => (console.log('  ' + e.message), false)));
  await dev.background();
  await sleep(300);   // the thing held: the app away a moment, as a person leaves it (a pause inside one gesture)
  looked = looks();
  await dev.resume();
  await looked();
  // a timeout here is the check's red: the check below says it
  const said2 = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 25000, 'the notice').catch(() => '');
  expect('the open deck page says the deck was changed on the partner, the changes kept',
        said2.includes('This deck was changed on ' + pname) && /kept/.test(said2), said2);
  await p.evaluate(() => { window.__cnBefore = 1; });
  looked = looks();
  await tap('[data-sync-changed] [data-sc=primary]', {scroll: false});
  await waitFor(() => !window.__cnBefore && document.querySelectorAll('#ad-rows').length && !document.querySelector('[data-sync-changed]'), null, 20000, 'the deck again');
  // the reloaded deck's own look done, its rows and its half-written card standing
  await looked();
  await still(() => p.evaluate(() => [document.querySelectorAll('#ad-rows > *').length, !!document.querySelector('.ad-halfway'),
                                      !!document.querySelector('.exa-sheet.dk-in')]), 'the reloaded deck', {quiet: 300, ms: 10000});
  const after = await p.evaluate(m => ({half: !!document.querySelector('.ad-halfway') || !!document.querySelector('.exa-sheet.dk-in'), theirs: document.body.textContent.includes(m) || null}), mark);
  const items = ((await get('/exercises/api/decks/' + DECK)).json || {}).items || [];
  expect('Reload: the deck as the partner changed it', JSON.stringify(items).includes(mark));
  expect('…and the half-written exercise survived', after.half && JSON.stringify((await get('/__drafts/' + encodeURIComponent('exercise:' + DECK + ':new'))).json || {}).includes('lighthouse'), JSON.stringify(after));
  expect('no notice again after the reload', !(await noticeText()), await noticeText());

  /* ---------------- no draft: Reload to see it, no Look at theirs */
  console.log('\n== with no draft');
  const dj = (await get('/__drafts')).json || {};
  for (const d of dj.drafts || []) await send('DELETE', '/__drafts/' + encodeURIComponent(d.key));
  looked = looks();
  await dev.open('/exercises/deck/' + DECK + '/');
  await waitFor(() => document.querySelectorAll('#ad-rows').length, null, 15000, 'the deck page');
  await looked();
  const mark2 = 'PARTNER AGAIN ' + Date.now().toString(36);
  const it2 = JSON.parse(await Deno.readTextFile(item));
  if (typeof it2.markdown === 'string') it2.markdown = it2.markdown.replace(/\n?$/, '\n\n' + mark2 + '\n'); else it2.note = mark2;
  await Deno.writeTextFile(item, JSON.stringify(it2, null, 1));
  await syncedUntil(itemHere(mark2), 'the partner’s second change on the device');
  await dev.background();
  await sleep(300);   // the thing held: the app away a moment, as a person leaves it (a pause inside one gesture)
  looked = looks();
  await dev.resume();
  await looked();
  // a timeout here is the check's red: the check below says it
  const said3 = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 25000, 'the notice').catch(() => '');
  expect('no draft: "Reload to see it", and no Look at theirs', /Reload to see it/.test(said3) && !(await p.$('[data-sync-changed] [data-sc=theirs]')), said3);
  await tap('[data-sync-changed] [data-sc=later]', {scroll: false});
  expect('× puts it away', !(await noticeText()));

  expect('no page error', !flags.stack, flags.stack || '');
} catch (e) {
  check(false, 'the suite ran to its end', String(e.stack || e).slice(0, 900));
} finally {
  await dev.close();
}
done();
