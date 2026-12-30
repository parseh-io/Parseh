// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A PAGE OF THE APP MODE IS WAITED FOR (a0.8.8), for the suites that drive the kit's sheets by touch on
   tests/lib/applaunch.mjs's device (tests/app_settings.mjs, tests/app_media_edit.mjs); frames and soft serve any
   page of Parseh's (tests/glossjob_pages.mjs, tests/html_guide.mjs).  Internal: under tests/, which
   no release carries.  Each of these stands where those suites had a fixed pause; all of them are the toolbox's waits
   (tests/lib/check.mjs), so each throws on its timeout and says what it last saw.

     await calm(page, what)     THE KIT AT REST: every sheet that is open is in, none is on its way out (lib/devkit.js
                                keeps a closed one 220 ms, and its scrim with it), nothing of the kit slides or fades
     await drawn(page, what)    THE PAGE DRAWN: loaded, its fonts in, every request it made answered (not the long
                                question /__work, nor a film), and its text, its height and its scroll standing still
     await tapOn(page, sel, what, {center})   a finger on the first of `sel` in sight, the kit at rest before (a sheet
                                sliding in is not where it will stay) and after (what the tap set going has ended).
                                The toolbox's tap: a target covered by another thing is refused, naming it
     await backStep(dev, what)  Android's back, waited for until it has done its one step (a sheet closed, a mode or
                                a mark gone, a pane or a page left)
     await soon(page, pred, arg, what, {ms})   a wait whose own CHECK COMES RIGHT AFTER IT: the answer, or false once
                                the time is over (said in the log), so that the check is red and the suite goes on.
                                Never for a wait no check reads: onPage() is for those.  soft(until(…)): the same of
                                any wait of the toolbox
     await syncNow(dev)         a sync of the device with its computer, asked now and over: what was changed on either
                                side before the call has gone through it (every sync looks at both trees first)
     await syncOver(dev)        no sync of the device with its computer under way
     await frames(page)         two frames: what was just asked of the page has been drawn */
import { onPage, sleep, tap, until, watch } from './check.mjs';

export const frames = page => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))))
  .catch(() => false);                                 // the page is being left: there is nothing of it to be drawn

const KIT = '.dk-sheet, .dk-scrim, .dk-band, .dk-pickbar, .dk-pencil, .dk-actionbar, .pg-panel';
function atRest(kit) {
  if (document.querySelector('.dk-sheet.dk-out, .dk-scrim.dk-out')) return false;
  if ([...document.querySelectorAll('.dk-sheet[data-dkit]')].some(s => !s.classList.contains('dk-in'))) return false;
  // the CSS transitions and animations under way; one that repeats for ever (a spinner) is no slide
  return !document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.target && a.effect.target.closest &&
    Number.isFinite(a.effect.getComputedTiming().endTime) && a.effect.target.closest(kit));
}
export async function calm(page, what) {
  await frames(page);                                  // a class just set has started its transition by then
  await onPage(page, atRest, KIT, what + ': the kit at rest', {ms: 10000, every: 40});
}

/* The requests a page has asked and not had answered.  Told from the page's own events, from the first time it is
   asked for: a suite says asked(page) as it gets its page. */
const ASKED = new WeakMap();
// What a page asks behind its own drawing: the long question of the work under way, and the worker that asks it (a page
// being left starts one more, whose end is never told)
const BEHIND = ['/__work', '/lib/syncprogress.js'];
export function asked(page) {
  let open = ASKED.get(page);
  if (open) return open;
  ASKED.set(page, open = new Set());
  page.on('request', r => {
    if (!['media', 'websocket', 'eventsource', 'ping'].includes(r.resourceType()) && !BEHIND.includes(new URL(r.url()).pathname)) open.add(r);
  });
  // A write, or a refusal, is answered when its answer comes.  The pages read of it no more than r.ok (Devkit.draft's
  // clear), and Chromium may never say `requestfinished` of an answer whose body nobody reads
  page.on('response', r => { if (r.status() >= 400 || !['GET', 'HEAD'].includes(r.request().method())) open.delete(r.request()); });
  page.on('requestfinished', r => open.delete(r));
  page.on('requestfailed', r => open.delete(r));
  // a new document: what the one before it had asked is heard by nobody, also what it asked while it was being left
  // (and an address changed in place, a pushState, is no new document: it had no request of its own)
  let own = null;
  page.on('request', r => { if (r.isNavigationRequest() && r.frame() === page.mainFrame()) own = r; });
  page.on('framenavigated', f => { if (f === page.mainFrame() && own) { for (const r of [...open]) if (r !== own) open.delete(r); own = null; } });
  return open;
}
const shape = () => ({whole: document.readyState === 'complete' && document.fonts.status === 'loaded', at: location.href,
  text: document.body.innerHTML.length, height: document.documentElement.scrollHeight, y: Math.round(scrollY)});
export async function drawn(page, what, {quiet = 300, ms = 30000} = {}) {
  const open = asked(page);
  let last = '', since = Date.now();
  await until(async () => {
    const now = await page.evaluate(shape), s = JSON.stringify(now);
    if (open.size || !now.whole || s !== last) { last = s; since = Date.now(); return null; }
    return Date.now() - since >= quiet;
  }, what + ' drawn', {ms, every: 50, show: () => 'not answered: ' + ([...open].map(r => r.url()).join(' ') || 'nothing') + '; the page ' + last});
  await calm(page, what);
}

export async function soft(wait) {
  try { return await wait; }
  catch (e) {
    if (!/^FAIL: waited/.test(e.message)) throw e;
    console.log('  (' + e.message.slice(6, 2500) + ')');
    return false;
  }
}
export const soon = (page, pred, arg, what, {ms = 15000} = {}) => soft(onPage(page, pred, arg, what, {ms}));

export async function tapOn(page, sel, what, {center = false} = {}) {
  what = what || 'a tap on ' + sel;
  await calm(page, 'before ' + what);
  const loc = typeof sel === 'string' ? page.locator(sel).filter({visible: true}).first() : sel;
  if (center) await loc.evaluate(e => e.scrollIntoView({block: 'center', inline: 'nearest'}));
  await tap(page, loc, what);
  await calm(page, what);
}

// what back can change, on any page of the app
const layers = () => ({at: location.href, panes: [...document.querySelectorAll('[data-pane]')].map(p => !!p.offsetParent),
  sheets: document.querySelectorAll('.dk-sheet[data-dkit].dk-in').length, bars: document.querySelectorAll('.dk-band, .dk-pickbar').length,
  picked: document.querySelectorAll('.dk-picked').length});
export async function backStep(dev, what = 'back') {
  const w = await watch(() => dev.page.evaluate(layers), what);
  const said = await dev.back();
  await w.changed({ms: 10000});
  await calm(dev.page, what);
  return said;
}

/* The status is `idle` only when the whole of a sync is over, both its ways (lib/syncexchange.py status()).  One under
   way may have looked at the trees before the change: it is waited out first, and the sync counted is one BEGUN after
   the asking, its pull and then its send. */
const syncStatus = async dev => Object.values((await dev.devicePost('/settings/api/devices/overview')).body.status.partners)[0] || {};
async function syncUntil(dev, holds, what, ms) {
  let seen = null;
  return until(async () => holds(seen = await syncStatus(dev)) && seen, what, {ms, every: 300, show: () => JSON.stringify(seen).slice(0, 600)});
}
export const syncOver = (dev, {ms = 240000} = {}) => syncUntil(dev, s => s.state === 'idle', 'the sync under way to end', ms);
export async function syncNow(dev, {ms = 240000} = {}) {          // `ms` for the two waits together
  const end = Date.now() + ms;
  await syncOver(dev, {ms});
  const t0 = Date.now() / 1000;
  await sleep(20);                               // begun after t0, on a clock that stands while everybody works too
  await dev.devicePost('/settings/api/devices/sync-now', {});
  return syncUntil(dev, s => s.state === 'idle' && s.started > t0 && s.sent && s.sent.at >= s.started, 'the sync asked now to end', end - Date.now());
}
