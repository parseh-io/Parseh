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
import { startDevice, settle } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
function check(name, ok, detail = '') {
  results.push({name, ok: !!ok, detail});
  console.log((ok ? '  ok   ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + String(detail).slice(0, 500) : ''));
  return !!ok;
}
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
async function tap(sel, {scroll = true} = {}) {
  if (scroll) await p.evaluate(s => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); }, sel);
  await sleep(80);
  const r = await rect(sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(200);
}
async function waitFor(fn, arg, ms = 15000, what = '') {
  const t = Date.now();
  for (;;) {
    let v = false; try { v = await p.evaluate(fn, arg); } catch (_) {}
    if (v) return v;
    if (Date.now() - t > ms) throw Error('waited ' + ms + ' ms for ' + (what || String(fn)) + ' on ' + p.url());
    await sleep(200);
  }
}
async function until(fn, ms = 30000, every = 400) {
  const t = Date.now();
  for (;;) { const v = await fn(); if (v) return v; if (Date.now() - t > ms) return v; await sleep(every); }
}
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
  }, 180000, 700);
}

try {
  console.log('\n== the device makes a document, pairs, syncs');
  const md = 'title: Changed elsewhere\nlang: en\n\n# Changed elsewhere\n\nA first paragraph written on the device.\n';
  const made = await send('POST', '/studio/api/docs', {markdown: md});
  const DOC = ((made.json || {}).meta || made.json || {}).id;
  check('a document made on the device', !!DOC, JSON.stringify(made.json).slice(0, 200));
  const paired = await dev.pair();
  check('paired with the real partner', paired.status === 200, JSON.stringify(paired.body).slice(0, 200));
  const st = (await dev.devicePost('/settings/api/devices/state')).body;
  pid = st.partners[0].id; pname = st.partners[0].name;
  const s1 = await syncNow();
  check('synced: pulled and sent', s1 && s1.last && s1.last.complete, JSON.stringify(s1).slice(0, 300));
  const pdoc = (await filesUnder(Pt, q => q.endsWith('.md') && q.includes(DOC)))[0];
  check('the partner holds the document', !!pdoc, Pt);
  const DECK = 'english/everyday-english';
  const pitems = await filesUnder(Pt, q => q.includes('/' + DECK + '/items/') && q.endsWith('.json'));
  check('the partner holds the deck', pitems.length > 0);

  /* ---------------- THE EDITOR: a draft, the partner's change while the editor was away, reopened */
  console.log('\n== the editor (3D): changed on the partner while away');
  await dev.open('/studio/doc/' + DOC + '/edit'); await settle(p, 800);
  await waitFor(() => window.__appEdit && document.querySelector('#src'), null, 20000, 'the editor');
  await sleep(500);
  check('no notice on a page nobody changed', !(await noticeText()));
  await p.evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await p.keyboard.insertText('MY UNSAVED LINE.\n');
  await p.evaluate(() => document.activeElement.blur());
  await sleep(1500);
  await dev.open('/studio/'); await settle(p, 600);      // the editor left: its lease let go, its draft kept
  const kept = (await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {};
  check('the editor’s draft is on the server', JSON.stringify(kept).includes('MY UNSAVED LINE.'), JSON.stringify(kept).slice(0, 200));
  await Deno.writeTextFile(pdoc, (await Deno.readTextFile(pdoc)) + '\nTHEIRS: a line written on the partner.\n');
  await sleep(3000);
  await syncNow();
  const dfile = (await filesUnder(D, q => q.endsWith('.md') && q.includes(DOC)))[0];
  check('the partner’s line reached the device’s file', (await Deno.readTextFile(dfile)).includes('THEIRS: a line written on the partner.'));
  await dev.open('/studio/doc/' + DOC + '/edit'); await settle(p, 800);
  await waitFor(() => window.__appEdit && document.querySelector('#src') && document.querySelector('#src').value.includes('MY UNSAVED LINE.'), null, 20000, 'the draft back');
  const said = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 15000, 'the notice').catch(() => '');
  check('reopened: the page says the document was changed on the partner, by name, the changes kept',
        said.includes('This document was changed on ' + pname) && /Your changes not yet saved are kept/.test(said), said + ' / ' + pname);
  check('…and the draft is in the text', await p.evaluate(() => document.querySelector('#src').value.includes('MY UNSAVED LINE.')));
  const t1 = await noticeTargets();
  check('the notice’s buttons are 48 px (Reload, Look at theirs, ×)', t1.length === 3 && t1.every(x => x >= 48), JSON.stringify(t1));
  check('no sideways scroll with the notice', await p.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth + 1));
  await tap('[data-sync-changed] [data-sc=theirs]', {scroll: false});
  await waitFor(() => document.querySelector('[data-sync-changed=aside]') && window.__appEdit, null, 20000, 'theirs');
  await sleep(600);
  const theirs = await p.evaluate(() => ({src: document.querySelector('#src').value, bar: document.querySelector('[data-sync-changed]').textContent}));
  check('Look at theirs: the page on the partner’s text, without mine', theirs.src.includes('THEIRS: a line written on the partner.') && !theirs.src.includes('MY UNSAVED LINE.'), JSON.stringify(theirs).slice(0, 300));
  check('…and it says mine are kept aside', /kept aside/.test(theirs.bar) && theirs.bar.includes(pname), theirs.bar);
  const asideKept = (await get('/__drafts/' + encodeURIComponent('sync-aside:' + (await p.evaluate(() => ParsehLease.changed().unit))))).json || {};
  check('…on the server, not lost', JSON.stringify(asideKept).includes('MY UNSAVED LINE.'));
  await tap('[data-sync-changed] [data-sc=primary]', {scroll: false});
  await waitFor(() => window.__appEdit && document.querySelector('#src') && document.querySelector('#src').value.includes('MY UNSAVED LINE.'), null, 20000, 'mine back');
  await sleep(2500);
  check('Bring mine back: my text again, and no notice once seen', !(await noticeText()), await noticeText());

  /* ---------------- THE DECK: a half-written exercise; the partner's change synced while the page is open */
  console.log('\n== the deck (3C): changed on the partner while open');
  await dev.open('/exercises/deck/' + DECK + '/'); await settle(p, 1200);
  await waitFor(() => document.querySelectorAll('#ad-rows').length, null, 15000, 'the deck page');
  await sleep(2000);
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'));
  await tap('.exa-tile[data-type="match-translations"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in')); await sleep(500);
  await p.evaluate(() => { const f = document.querySelector('.exa-sheet .ex-form-list textarea'); f.id = 'pair-left'; });
  await tap('#pair-left'); await p.keyboard.insertText('lighthouse'); await sleep(1400);
  await dev.back(); await sleep(600);
  check('the exercise half written is kept (the card on the deck)', await p.evaluate(() => !!document.querySelector('.ad-halfway')));
  // the partner changes an exercise of the deck
  const item = pitems[0];
  const it = JSON.parse(await Deno.readTextFile(item));
  const mark = 'PARTNER EDIT ' + Date.now().toString(36);
  if (typeof it.markdown === 'string') it.markdown = it.markdown.replace(/\n?$/, '\n\n' + mark + '\n');
  else it.note = mark;
  await Deno.writeTextFile(item, JSON.stringify(it, null, 1));
  await sleep(3000);
  await syncNow();
  check('the partner’s exercise reached the device', (await filesUnder(D, q => q.includes('/' + DECK + '/items/'))).some(q => Deno.readTextFileSync(q).includes(mark)));
  await dev.background(); await sleep(300); await dev.resume();
  const said2 = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 25000, 'the notice').catch(() => '');
  check('the open deck page says the deck was changed on the partner, the changes kept',
        said2.includes('This deck was changed on ' + pname) && /kept/.test(said2), said2);
  await tap('[data-sync-changed] [data-sc=primary]', {scroll: false});
  await sleep(1500);
  await waitFor(() => document.querySelectorAll('#ad-rows').length && !document.querySelector('[data-sync-changed]'), null, 20000, 'the deck again');
  await sleep(1500);
  const after = await p.evaluate(m => ({half: !!document.querySelector('.ad-halfway') || !!document.querySelector('.exa-sheet.dk-in'), theirs: document.body.textContent.includes(m) || null}), mark);
  const items = ((await get('/exercises/api/decks/' + DECK)).json || {}).items || [];
  check('Reload: the deck as the partner changed it', JSON.stringify(items).includes(mark));
  check('…and the half-written exercise survived', after.half && JSON.stringify((await get('/__drafts/' + encodeURIComponent('exercise:' + DECK + ':new'))).json || {}).includes('lighthouse'), JSON.stringify(after));
  check('no notice again after the reload', !(await noticeText()), await noticeText());

  /* ---------------- no draft: Reload to see it, no Look at theirs */
  console.log('\n== with no draft');
  const dj = (await get('/__drafts')).json || {};
  for (const d of dj.drafts || []) await send('DELETE', '/__drafts/' + encodeURIComponent(d.key));
  await dev.open('/exercises/deck/' + DECK + '/'); await settle(p, 1200); await sleep(2000);
  const mark2 = 'PARTNER AGAIN ' + Date.now().toString(36);
  const it2 = JSON.parse(await Deno.readTextFile(item));
  if (typeof it2.markdown === 'string') it2.markdown = it2.markdown.replace(/\n?$/, '\n\n' + mark2 + '\n'); else it2.note = mark2;
  await Deno.writeTextFile(item, JSON.stringify(it2, null, 1));
  await sleep(3000);
  await syncNow();
  await dev.background(); await sleep(300); await dev.resume();
  const said3 = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 25000, 'the notice').catch(() => '');
  check('no draft: "Reload to see it", and no Look at theirs', /Reload to see it/.test(said3) && !(await p.$('[data-sync-changed] [data-sc=theirs]')), said3);
  await tap('[data-sync-changed] [data-sc=later]', {scroll: false});
  check('× puts it away', !(await noticeText()));

  check('no page error', !flags.stack, flags.stack || '');
} catch (e) {
  check('the suite ran to its end', false, String(e.stack || e).slice(0, 900));
} finally {
  await dev.close();
  const bad = results.filter(r => !r.ok);
  console.log(`\n${results.length - bad.length} passed, ${bad.length} failed`);
  Deno.exit(bad.length ? 1 : 0);
}
