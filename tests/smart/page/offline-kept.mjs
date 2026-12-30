// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK OR A VIDEO KEPT ON A DEVICE: what the button, the sheet and the lines say while it comes and however it ends (lib/keep.js), with what the
   worker decides at the end of a download (lib/sw.js settle) and when it looks at what is here (check, renew); and what is on the device after.
   (tests/mobile_pages.mjs's background and update, a0.8.8.)  A real worker, a real download, a real update: journey/offline-*.mjs. */
import { page, ROOT } from '../stage.mjs';

/* THE WORKER IN THE PAGE.  A stage lets no service worker in, so lib/sw.js runs in the page it serves, with a `self` of its own: the caches are the
   browser's, the asks reach the scene.  THE BROWSER'S OWN DOWNLOAD is a list in the browser's storage, which every tab reads and a refresh does
   not lose: a test says how far one is (`comes`) and when it ends (`ends`), and only then are its files asked for.  Chromium's own:
   journey/offline-keep.mjs and offline-killed.mjs. */
function worker(src) {
  if (window.top !== window) return;
  const on = {}, C = new EventTarget(), tabs = new BroadcastChannel('stand-in worker'), B = {no: false}, live = {}, KEY = '__downloads';
  const list = () => JSON.parse(localStorage.getItem(KEY) || '[]'), write = l => localStorage.setItem(KEY, JSON.stringify(l));
  const hear = d => C.dispatchEvent(new MessageEvent('message', {data: d})), one = {postMessage: hear};
  tabs.onmessage = e => hear(e.data);
  const every = {postMessage: d => { tabs.postMessage(d); hear(structuredClone(d)); }};
  const says = (kind, e) => { let p = Promise.resolve(); if (on[kind]) on[kind](Object.assign(e, {waitUntil(q) { p = window.__stage.kept(Promise.resolve(q)); }})); return p; };
  /* one download as the page and the worker see it */
  const reg = id => live[id] = live[id] || Object.assign(new EventTarget(), {id, result: '', failureReason: '', abort: async () => { if (!list().some(d => d.id === id)) return false; B.ends(id, 'abort'); return true; }});
  const fill = r => { const d = list().find(d => d.id === r.id); if (d) Object.assign(r, {downloaded: d.downloaded, downloadTotal: d.total}); return r; };
  B.list = list;
  B.comes = (part, n) => { const l = list(), d = l.find(d => d.id.split(':')[2] === part); d.downloaded = n; write(l); fill(reg(d.id)).dispatchEvent(new Event('progress')); };
  B.ends = (id, how, why = '') => {
    const d = list().find(d => d.id === id || d.id.split(':')[2] === id);
    write(list().filter(x => x.id !== d.id));
    const r = fill(reg(d.id)); r.failureReason = why; delete live[d.id];
    r.matchAll = async () => d.urls.map(url => ({request: new Request(url), responseReady: how === 'success' ? fetch(url) : Promise.reject(new Error('it had not come'))}));
    return says('backgroundfetch' + how, {registration: r, updateUI: async () => {}});
  };
  const sw = {postMessage: d => { says('message', {data: structuredClone(d), source: one}); }, state: 'activated'};
  const registration = {active: sw, waiting: null, installing: null, update: async () => registration, addEventListener() {}, backgroundFetch: {
    getIds: async () => list().map(d => d.id), get: async id => list().some(d => d.id === id) ? fill(reg(id)) : undefined,
    fetch: async (id, asks, o = {}) => { if (B.no) throw new TypeError('refused'); const l = list(); l.push({id, urls: asks.map(r => new URL(r.url).pathname + new URL(r.url).search), total: o.downloadTotal || 0, downloaded: 0, title: o.title}); write(l); return fill(reg(id)); }}};
  Object.assign(C, {controller: sw, ready: Promise.resolve(registration), getRegistration: async () => registration, register: async () => registration});
  Object.defineProperty(navigator, 'serviceWorker', {value: C});
  const permissions = navigator.permissions.query.bind(navigator.permissions);
  navigator.permissions.query = q => q.name === 'background-fetch' ? Promise.resolve({state: B.no ? 'denied' : 'granted'}) : permissions(q);
  // a page opened, asked of the worker as the browser asks it
  B.follow = async url => { let p; says('fetch', {request: new Request(url), respondWith: q => { p = q; }}); return (await p).text(); };
  new Function('self', 'skipWaiting', src)({addEventListener: (k, f) => { on[k] = f; }, skipWaiting() {}, registration, location, crypto, clients: {matchAll: async () => [every], claim() {}}}, () => {});
  window.__sw = B;
}
const SW = Deno.readTextFileSync(ROOT + '/lib/sw.js');

const LEAVE = ' — you can leave this page', PART = 'part1.mp3', SLOW = 'slow.wav', NEWS = '.kp-news .kp-newsline', PJS = '/lib/parseh.js', MPJ = '/lib/mobileplayer.js';
const REFUSED = 'Chrome will not download for Parseh in the background — turn on Automatic downloads for this site in Chrome’s Site settings.';
const button = t => t.text('.kp-keep'), said = t => t.text('#parseh-toast');
const downloads = t => t.see(() => __sw.list().map(d => d.id.split(':')[2]));
const comes = (t, part, n) => t.see(([part, n]) => __sw.comes(part, n), [part, n]).then(() => t.settle());
const ends = async (t, part, how = 'success', why = '') => { await t.see(([part, how, why]) => __sw.ends(part, how, why), [part, how, why]); await t.move(2000); };
/* the notification's Cancel */
const cancel = async (t, part) => { await t.see(async part => { const b = (await navigator.serviceWorker.getRegistration()).backgroundFetch; return (await b.get((await b.getIds()).find(i => i.split(':')[2] === part))).abort(); }, part); await t.move(2000); };
const written = (t, id) => t.see(id => JSON.parse(localStorage.getItem('parseh_kept') || '{}')[id] || null, id);
/* what is on the device: is each of these in its cache? */
const has = (t, id, ...urls) => t.see(async ([name, urls]) => { const o = []; for (const u of urls) o.push(await caches.has(name) && !!await (await caches.open(name)).match(u, {ignoreVary: true})); return o; }, [id.startsWith('/') ? 'parseh-kept-' + id : id, urls]);
async function sheet(t) {
  if (await t.shown('.pg-panel')) await t.key('Escape');
  await t.press('[data-parseh-gear]');
  if (await t.shown('[data-pg-index=interface]')) await t.press('[data-pg-index=interface]');
  await t.press('.kp-keep');
}
/* exactly these recordings ticked */
async function pick(t, ...names) { for (const [v, on] of await t.see(() => [...document.querySelectorAll('.kp-row input')].filter(b => /\/audio\//.test(b.value)).map(b => [b.value, b.checked]))) if (on !== names.some(n => v.endsWith('/' + n))) await t.press(`.kp-row input[value="${v}"]`); }
async function keep(t, ...names) { await sheet(t); await pick(t, ...names); await t.press('.kp-go'); }
const kept = (name, fn, more = {}) => page('kept: ' + name, {scene: 'offline/kept', form: 'mobile', ...more}, async t => {
  await t.page.context().addInitScript(worker, SW);
  const id = t.notes.book, audio = n => id.replace(/reader\/$/, 'audio/') + n;
  await t.open(id);
  await fn(t, {id, audio, title: (await t.get(id + '__offline')).title});
});

kept('a book comes, its page left', async (t, {id, audio, title}) => {
  await sheet(t); await pick(t, PART);
  await t.see(() => { const g = document.querySelector('.kp-go'); g.click(); g.click(); });
  await t.settle();
  t.eq(await downloads(t), ['text', 'rec'], 'two presses at once, as a thumb makes them, are one keep: its text, then its recording');
  t.has(await button(t), /^Keeping… 0% — you can leave this page$/, 'the button says that it comes, and that the page may be left');
  await comes(t, 'text', 1000000);
  t.has(await button(t), /^Keeping… [1-9]\d?% — you can leave this page$/, 'and how far it is');
  const b = await t.second('/manifest.webmanifest');
  await t.page.close();
  await ends(b, 'text'); await ends(b, 'rec');
  t.eq(await written(b, id), null, 'come with no page of Parseh open: put away, and not written down yet');
  t.eq([await has(b, id, id, audio(PART), PJS), await has(b, 'parseh-shared', PJS)], [[true, true, false], [true]], "the book's files in its own cache, Parseh's own in the shared one");
  await b.open('/?mode=mobile');
  t.eq(await b.text(NEWS), title + ' is on this phone now', 'the next page opened says so, at its foot');
  const e = await written(b, id), made = await t.get(id + '__offline');
  t.eq([e.version, e.media], [made.version, [audio(PART)]], 'and writes it down as the press would have');
  await b.move(3000);
  t.eq(await b.see(async () => (await (await caches.open('parseh-jobs')).keys()).length), 0, 'no note of it is left behind');
  await b.reload();
  t.eq(await b.count('.kp-news'), 0, 'said once: the page opened after it says nothing');
  await b.open(id);
  t.has(await button(b), 'Change what is kept', "the book's own page offers to change what is kept");
});

kept('cancelled before anything had come', async (t, {id, title}) => {
  await keep(t, PART);
  await cancel(t, 'text');
  t.eq(await said(t), title + ': stopped from the notification — nothing of it had come yet', 'the line says so');
  t.has(await button(t), /^Keep on this phone/, 'the button offers to keep it');
  t.eq([await downloads(t), await written(t, id), await t.see(id => caches.has('parseh-kept-' + id), id)], [[], null, false], 'both downloads are stopped, nothing is written down, no empty cache is left');
});

kept('cancelled after its text had come', async (t, {id, audio, title}) => {
  await keep(t, SLOW);
  await ends(t, 'text');
  await comes(t, 'rec', 4000000);
  await cancel(t, 'rec');
  t.eq(await said(t), title + ': stopped from the notification — what had come is on this phone', 'the line says so');
  t.eq([!!await written(t, id), await has(t, id, id, audio(SLOW))], [true, [true, false]], 'the text is kept and written down; the recording that had not finished is not here');
  await sheet(t);
  t.eq(await t.see(u => document.querySelector(`.kp-row input[value="${u}"]`).checked, audio(SLOW)), false, 'and Change what is kept shows that recording unticked');
});

kept('a recording the computer no longer has', async (t, {id, audio, title}) => {
  await sheet(t); await pick(t, SLOW);
  await t.later('the recording is taken away');
  await t.press('.kp-go');
  await ends(t, 'text'); await ends(t, 'rec');
  t.eq(await said(t), title + ': 1 of its files is no longer on the computer', 'said as that');
  t.eq([!!await written(t, id), await has(t, id, id, audio(SLOW))], [true, [true, false]], 'and what arrived stays');
  t.has(await button(t), 'Change what is kept', 'the book is kept');
}, {refusals: [/slow\.wav/]});

kept('no room for a recording', async (t, {id, audio, title}) => {
  await keep(t, SLOW);
  await ends(t, 'text');
  await ends(t, 'rec', 'fail', 'quota-exceeded');
  t.eq(await said(t), title + ': no room on this phone for 1 of its files', 'said in its own words');
  t.eq([!!await written(t, id), await has(t, id, id, audio(SLOW))], [true, [true, false]], 'the text is kept, the recording is not');
});

kept('little room, said before it starts', async (t, {title}) => {
  await t.see(() => { navigator.storage.estimate = async () => ({usage: 0, quota: 9e6}); });
  await keep(t, SLOW);
  t.has(await t.text('.kp-room'), /^Needs about [\d.]+ MB free while it arrives; this phone has 9(\.0)? MB$/, 'the sheet says what it needs and what there is');
  t.eq([await t.text('.kp-go'), await downloads(t)], ['Keep it anyway', []], 'nothing is fetched yet, and the press reads Keep it anyway');
  await t.press('.kp-go');
  await ends(t, 'text'); await ends(t, 'rec');
  t.eq(await said(t), title + ' is on this phone now', 'pressed anyway, it goes ahead and arrives');
});

kept('a second book, and a computer gone silent', async (t, {id, audio, title}) => {
  const other = t.notes.others[0], b = await t.second(other);
  await keep(t, PART);
  await t.move(1000);
  await sheet(b); await b.press('.kp-go');
  await b.move(2000);
  t.eq(await button(b), 'Waiting for ' + title + LEAVE, 'the second waits behind the first, and says so');
  await comes(t, 'rec', 20000);
  const h = t.holdAnswer(/^GET \/__activity/);
  await t.move(20000);
  t.has(await button(t), LEAVE, 'twenty seconds of silence are not a computer gone');
  await t.move(50000);
  t.has(await button(t), /^Keeping… \d+% — waiting for the computer$/, 'after a minute and more the first says what it waits for');
  await h.go();
  const theirs = await t.see(() => __sw.list().map(d => d.id)), mine = p => theirs.find(i => i.split(':')[2] === p && i.endsWith(':' + id));
  await ends(t, mine('text')); await ends(t, mine('rec'));
  t.eq([(await written(t, id)).media, await has(t, id, audio(PART))], [[audio(PART)], [true]], 'the first arrives');
  for (const i of theirs.filter(i => i.endsWith(':' + other))) await ends(b, i);
  t.ok(await written(b, other), 'and the second after it');
}, {refusals: [/timings\.json/]});

kept('a page refreshed while its book comes', async (t, {id, audio, title}) => {
  await keep(t);
  await ends(t, 'text');
  await keep(t, PART);
  t.eq(await downloads(t), ['rec'], 'Save on a book that is here fetches what is new alone');
  await comes(t, 'rec', 20000);
  await t.reload();
  await t.move(2000);
  t.has(await button(t), /^Keeping… [1-9]\d?% — you can leave this page$/, 'the refreshed page takes the keep up where it is');
  await ends(t, 'rec');
  t.eq(await t.text(NEWS), title + ' is on this phone now', 'when it arrives, that page says so');
  t.eq([(await written(t, id)).media, await has(t, id, audio(PART))], [[audio(PART)], [true]], 'and writes it down');
});

kept('stopped from the list of what is kept', async (t, {id, audio, title}) => {
  await keep(t, SLOW);
  await ends(t, 'text');
  await comes(t, 'rec', 4000000);
  await t.open('/m/kept/');
  await t.move(2000);
  t.has(await t.text('.m-coming'), /^coming — [1-9]\d?%$/, 'the list says that it comes, and how far it is');
  t.eq([await t.count('.m-keptstop'), await t.count('.m-keptoff:not(.m-keptstop)')], [1, 0], 'with Stop in the place of Remove');
  await t.press('.m-keptstop');
  await t.move(2000);
  t.eq(await t.text('.m-keptnews'), title + ': stopped on this phone — what had come is on this phone', 'Stop says that it was stopped here');
  t.eq([await t.count('.m-coming'), await t.count('.m-keptoff:not(.m-keptstop)'), await has(t, id, id, audio(SLOW))], [0, 1, [true, false]], 'the list is drawn again: the book kept, with Remove, and the recording not here');
});

kept('the browser refuses', async (t, {id, audio}) => {
  await t.see(() => { __sw.no = true; });
  await keep(t, PART);
  t.eq(await said(t), REFUSED, 'said plainly, with where to allow it');
  t.eq([await written(t, id), await downloads(t)], [null, []], 'nothing is fetched or written down');
  t.has(await button(t), /^Keep on this phone/, 'and the button offers it again');
  await t.see(() => { __sw.no = false; });
  await keep(t, PART);
  await ends(t, 'text'); await ends(t, 'rec');
  await t.see(() => { __sw.no = true; });
  t.page.once('dialog', d => d.accept());                    // "Give back …?"
  await keep(t, SLOW);
  t.eq(await said(t), REFUSED, 'a Save refused says the same');
  t.eq([(await written(t, id)).media, await has(t, id, audio(PART))], [[audio(PART)], [true]], 'and gives nothing back: the recording unticked is still here and written down');
});

kept('two tabs, one book', async (t, {id, audio, title}) => {
  const b = await t.second(id);
  await sheet(b); await pick(b, SLOW);
  await keep(t, PART);
  await b.press('.kp-go');
  await ends(t, 'text'); await ends(t, 'rec');
  await b.move(2000);
  t.eq(await said(b), title + ' was already coming onto this phone — change what is kept once it is in', 'the second tab takes up the keep already coming, and says so');
  t.eq([(await written(b, id)).media, await has(b, id, audio(SLOW))], [[audio(PART)], [false]], 'what is written down is what that keep brought, not its own choice');
});

/* A COPY HERE, as it is; or changed: `body` its new text, `digest` what it is said to have been kept with, `torn` a byte of it turned over */
const copy = (t, url, change) => t.see(async ([url, change]) => {
  const c = await caches.open('parseh-shared'), r = await c.match(url, {ignoreVary: true}), hex = async b => [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(x => x.toString(16).padStart(2, '0')).join('');
  if (change) {
    const head = new Headers(r.headers), was = new Uint8Array(await r.arrayBuffer()), body = change.body ? new TextEncoder().encode(change.body) : was;
    if (change.torn) body[body.length >> 1] ^= 255;
    if (change.digest || change.body) head.set('X-Parseh-Kept-Digest', change.digest || await hex(body));
    await c.put(url, new Response(body, {headers: head}));
  }
  const now = await c.match(url, {ignoreVary: true});
  return {kept: now.headers.get('X-Parseh-Kept-Digest'), sum: await hex(await now.arrayBuffer())};
}, [url, change || null]);
const whole = d => ({kept: d, sum: d});

kept('Parseh updated on the computer since', async (t, {id}) => {
  const now = Object.fromEntries((await t.get(id + '__offline')).shared.map(x => [x.url, x.digest]));
  await keep(t); await ends(t, 'text');
  t.eq([await copy(t, PJS), await copy(t, MPJ)], [whole(now[PJS]), whole(now[MPJ])], 'each copy carries the digest the computer gave it, and is that file');
  await sheet(t);
  t.eq([await t.text('.kp-check'), await t.count('.kp-row.kp-torn')], ['Looked at file by file: what is ticked is whole on this phone.', 0], 'before any update the sheet finds it whole and says no more');
  await t.press('.kp-no');

  // the release before: one script renewed since by a worker that wrote no digest down, one as it was
  const old = await copy(t, MPJ, {body: '// the release before'});
  await copy(t, PJS, {digest: '0'.repeat(64)});
  await sheet(t);
  t.has(await t.text('.kp-check'), 'is whole on this phone. 2 of its files were updated on the computer since they were kept', 'the two scripts of another release are called updated, and not broken');
  t.eq([await t.text('.kp-sum'), await t.count('.kp-row.kp-torn')], ['Nothing to change: what is ticked is whole on this phone.', 0], 'and Save would fetch nothing for them');
  t.eq([await copy(t, PJS), await copy(t, MPJ)], [whole(now[PJS]), old], 'the one that is the new file already has its digest written down, the other is left as it is');
  await t.press('.kp-no');

  await copy(t, MPJ, {torn: true});
  await sheet(t);
  t.has(await t.text('.kp-check'), /^One file kept here is no longer whole\./, 'a copy that is broken is still found, among the updated ones');
  t.lacks(await t.text('.kp-check'), 'updated', 'and is not called updated');
  await t.press('.kp-go');
  if (await t.count('.kp-room')) await t.press('.kp-go');
  await ends(t, 'text');
  t.eq(await copy(t, MPJ), whole(now[MPJ]), 'Save fetches it again, whole, with its digest');

  // a page that loads a script which changed: every copy of it is brought up to date
  await copy(t, PJS, {body: '// the release before'});
  await t.see(async url => { await (await caches.open('parseh-shell-1')).put(url, new Response('// the release before')); await __sw.follow(url); }, PJS);
  await t.settle();
  t.eq(await copy(t, PJS), whole(now[PJS]), 'a visit brings the new script into the kept copy');
  t.lacks(await t.see(async url => (await (await caches.open('parseh-shell-1')).match(url)).text(), PJS), 'the release before', "and into the way in's");
});

kept('a video', async t => {
  const id = t.notes.video;
  await t.open(id);
  await keep(t);
  t.eq(await downloads(t), [], "it is the worker's to bring: no download of the browser's");
  await t.move(2000);
  t.ok(await written(t, id), 'and it is kept');
  await sheet(t);
  t.eq([await t.text('.kp-check'), await t.count('.kp-row.kp-torn')], ['Looked at file by file: what is ticked is whole on this phone.', 0], 'every file of it whole');
});
