// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE LEFT OPEN WHILE SYNC TAKES A THING AWAY (a0.8.5; docs/sync.md "The delete box").  Two computers paired for
   real (tests/shelf_pair.py: A holds the seeded shelf, B takes it all at the first sync), B's pages open in Chromium,
   light and dark, a wide and a narrow window.  For each kind, A deletes a thing (its own door), the deletion reaches
   B, and then, on B's page that still shows it:
     * the Books page shown again (the tab come back to): the card is gone, the page drawn again;
     * a card still drawn (nothing reloaded): its delete opens the "already deleted" notice -- one button, OK, no red
       button -- and OK takes the card away, saying so;
     * the same for a video (the videos' shelf), a studio document and an exercise deck.
   Screenshots of each notice in TODOs' folder when a gallery is given.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/shelf_after_sync.mjs [gallery dir] */
import {chromium} from 'npm:playwright-core@1.52.0';

const root = await Deno.realPath(new URL('..', import.meta.url));
const python = Deno.env.get('PARSEH_PYTHON') || 'python3';
const GALLERY = Deno.args[0] || '';
if (GALLERY) await Deno.mkdir(GALLERY, {recursive: true});
let passed = 0;
const failed = [];
const assert = (v, m) => { if (!v) { failed.push(m); console.log('  FAIL', m); return false; } passed++; console.log('  ok', m); return true; };
const notes = [];
const note = m => { notes.push(m); console.log('  NOTE', m); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, ms = 60000, every = 300) {
  const end = Date.now() + ms;
  for (;;) {
    let v; try { v = await fn(); } catch (_) { v = null; }
    if (v || Date.now() > end) return v;
    await sleep(every);
  }
}
const exists = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };
const ls = p => { try { return [...Deno.readDirSync(p)].filter(e => e.isDirectory && !e.name.startsWith('.')).map(e => e.name).sort(); } catch (_) { return []; } };

const work = await Deno.makeTempDir({prefix: 'shelf-sync-', dir: Deno.env.get('TMPDIR') || undefined});
const pair = new Deno.Command(python, {args: [root + '/tests/shelf_pair.py', work], cwd: root,
  stdin: 'piped', stdout: 'piped', stderr: 'piped'}).spawn();
const writer = pair.stdin.getWriter();
const log = [];
for (const s of [pair.stdout, pair.stderr]) (async () => {
  const r = s.pipeThrough(new TextDecoderStream()).getReader();
  for (;;) { const {value, done} = await r.read(); if (done) break; log.push(value); }
})();
const ready = await until(() => { const l = log.join('').split('\n').find(x => x.startsWith('READY ')); return l && JSON.parse(l.slice(6)); }, 240000, 500);
if (!ready) { console.log(log.join('').slice(-3000)); throw Error('the two installs never came up'); }
const A = `http://127.0.0.1:${ready.A.port}`, B = `http://127.0.0.1:${ready.B.port}`;
const AT = ready.A.tree + '/root', BT = ready.B.tree + '/root';
console.log('A', A, '| B', B, '| A is', ready.a_name);
async function post(base, route, body, method = 'POST') {
  const r = await fetch(base + route, {method, headers: {'Content-Type': 'application/json', Origin: base}, body: body === undefined ? undefined : JSON.stringify(body)});
  let j = {}; try { j = await r.json(); } catch (_) { /* */ }
  return {status: r.status, body: j};
}
const syncNow = () => post(B, '/settings/api/devices/sync-now', {});

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
const errors = [];
async function pageOn(url, {dark = false, narrow = false} = {}) {
  const ctx = await browser.newContext({viewport: narrow ? {width: 420, height: 860} : {width: 1280, height: 900},
                                        colorScheme: dark ? 'dark' : 'light'});
  await ctx.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (_) { /* */ } }, dark ? 'dark' : 'light');
  // the theme follows the install's own preference (lib/prefs.js, newest wins), not this browser's storage: set it
  // there, as the page's theme button would
  const theme = dark ? 'dark' : 'light';
  await post(new URL(url).origin, '/__prefs', {by: 'shelf-after-sync', settings: {parseh_theme: {v: theme, at: Date.now() / 1000}}});
  const p = await ctx.newPage();
  p.on("console", m => { if (m.type() === "error") console.log("  console:", m.text().slice(0, 200)); });
  p.on('pageerror', e => { errors.push(url + ': ' + e.message); console.log('  pageerror:', e.message.slice(0, 200)); });
  await p.goto(url);
  await p.waitForFunction(t => (document.documentElement.getAttribute('data-theme') || 'light') === t, theme, {timeout: 10000})
    .catch(() => note(`the page is not ${theme}: ${url}`));
  return p;
}
async function shot(p, name) { if (GALLERY) await p.screenshot({path: `${GALLERY}/${name}.png`}); }
// what the notice says, and whether it has a red button
const notice = p => p.evaluate(() => {
  const g = document.querySelector('[data-sync-gone]'), d = document.querySelector('[data-sync-delete]');
  const box = g || d;
  if (!box) return null;
  return {gone: !!g, text: box.textContent, buttons: [...box.querySelectorAll('button')].map(b => b.textContent),
          red: [...box.querySelectorAll('button')].some(b => /179, 38, 30|b3261e/i.test(b.getAttribute('style') || ''))};
});
const toastText = p => p.evaluate(() => (document.getElementById('parseh-toast') || document.querySelector('#toast') || {}).textContent || '');

try {
  console.log('\n== B takes A\'s shelf at the first sync');
  const aBooks = ls(AT + '/books').flatMap(l => ls(AT + '/books/' + l).map(s => l + '/' + s));
  assert(aBooks.length >= 3, 'A holds books: ' + aBooks.join(', '));
  await syncNow();
  const allOnB = await until(() => aBooks.every(b => exists(BT + '/books/' + b + '/book.json')), 180000, 1000);
  assert(allOnB, 'every book of A is on B');

  for (const [mode, dark, narrow] of [['light-wide', false, false], ['dark-narrow', true, true]]) {
    console.log(`\n== the Books page, ${mode}`);
    const left = ls(BT + '/books').flatMap(l => ls(BT + '/books/' + l).map(s => l + '/' + s)).filter(b => exists(AT + '/books/' + b));
    const [shown, drawn] = left;
    const p = await pageOn(B + '/books/', {dark, narrow});
    const card = b => p.locator(`a.book[href="${b}/reader/index.html"]`).count();
    assert(await card(shown) === 1 && await card(drawn) === 1, `B's page shows ${shown} and ${drawn}`);
    // 1. the tab come back to, after the deletion arrived: drawn again without the card
    let r = await post(A, `/books/${shown}/__delete`, {});
    assert(r.status === 200 && r.body.ok, `A deletes ${shown}`);
    assert(await until(() => !exists(BT + '/books/' + shown), 90000), 'the deletion reached B');
    await sleep(1500);
    await p.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    assert(await until(async () => await card(shown) === 0, 15000), 'shown again, the page has no card for it (drawn again)');
    assert(await card(drawn) === 1, 'the other card is still there');
    // 2. a card still drawn: the page is not asked again
    r = await post(A, `/books/${drawn}/__delete`, {});
    assert(r.status === 200 && r.body.ok, `A deletes ${drawn}`);
    assert(await until(() => !exists(BT + '/books/' + drawn), 90000), 'the deletion reached B');
    await sleep(1500);
    assert(await card(drawn) === 1, 'the card is still drawn on the open page');
    await p.locator(`a.book[href="${drawn}/reader/index.html"] .card-del`).evaluate(e => e.click());
    const n = await until(() => notice(p), 10000, 150);
    assert(n && n.gone, 'the delete opens the "already deleted" notice: ' + (n && n.text));
    assert(n && /already deleted on/.test(n.text) && n.text.includes(ready.a_name), 'it says where it was deleted');
    assert(n && n.buttons.length === 1 && n.buttons[0] === 'OK' && !n.red, 'one button, OK, and no red button: ' + JSON.stringify(n && n.buttons));
    await shot(p, `books-already-deleted--${mode}`);
    await p.locator('[data-sync-gone] button').click();
    const said = await until(() => toastText(p).then(t => /already deleted/.test(t) ? t : ''), 8000, 100);
    assert(said, 'a toast says it was already deleted: ' + said);
    assert(await until(async () => await card(drawn) === 0, 15000), 'the card goes');
    await shot(p, `books-after--${mode}`);
    await p.context().close();
  }

  console.log('\n== the delete box of a book on both, and of one this computer no longer holds');
  {
    const left = ls(BT + '/books').flatMap(l => ls(BT + '/books/' + l).map(s => l + '/' + s)).filter(b => exists(AT + '/books/' + b));
    const [both, there] = left;
    const p = await pageOn(B + '/books/');
    const del = b => p.locator(`a.book[href="${b}/reader/index.html"] .card-del`).evaluate(e => e.click());
    await del(both);
    let n = await until(() => notice(p), 10000, 150);
    assert(n && !n.gone && /trash here/.test(n.text) && /kept there for a day/.test(n.text),
           'a book on both: the box says where it goes: ' + (n && n.text));
    await shot(p, 'books-delete-box');
    await p.keyboard.press('Escape');
    assert(await until(async () => !(await notice(p)), 5000, 150), 'Escape closes it, nothing deleted');
    assert(exists(BT + '/books/' + both) && exists(AT + '/books/' + both), 'the book is still on both');
    const unit = {kind: 'book', id: there};
    assert(await until(async () => ((await post(B, '/settings/api/devices/delete-choice', unit)).body.here || {}).ok, 60000),
           'B may remove ' + there + ' here');
    const r = await post(B, '/settings/api/devices/remove-here', unit);
    assert(r.status === 200 && !exists(BT + '/books/' + there), 'B removes it here only');
    await del(there);
    n = await until(() => notice(p), 10000, 150);
    assert(n && /not on this computer/.test(n.text) && n.text.includes(ready.a_name)
           && n.buttons.some(b => b.startsWith('Delete on every device')) && n.buttons.includes('Cancel')
           && !n.buttons.some(b => /this (computer|device) only/.test(b)),
           'a card of a book kept on A only: the box says where it is: ' + (n && n.text) + ' ' + JSON.stringify(n && n.buttons));
    await shot(p, 'books-kept-elsewhere-box');
    await p.keyboard.press('Escape');
    assert(await until(async () => !(await notice(p)), 5000, 150) && exists(AT + '/books/' + there), 'Escape: A keeps it');
    await p.context().close();
  }

  console.log('\n== a video');
  const vids = ls(AT + '/youtube/videos').flatMap(l => ls(AT + '/youtube/videos/' + l).map(s => l + '/' + s));
  if (assert(vids.length >= 1, 'A holds a video: ' + vids.join(', '))) {
    const [lang, vid] = vids[0].split('/');
    assert(await until(() => exists(BT + '/youtube/videos/' + vids[0]), 120000), 'the video is on B');
    const p = await pageOn(B + '/youtube/');
    const card = () => p.locator(`[data-del][data-body*="${vid}"]`).count();
    assert(await until(async () => await card() === 1, 15000), 'B\'s videos shelf shows it');
    // a second tab of the same page, left open: shown again after the deletion arrived, it draws itself again
    const p2 = await pageOn(B + '/youtube/');
    const card2 = () => p2.locator(`[data-del][data-body*="${vid}"]`).count();
    const r = await post(A, '/youtube/api/delete', {video: vid});
    assert(r.status === 200 && r.body.ok, 'A deletes it ' + JSON.stringify(r.body).slice(0, 200));
    assert(await until(() => !exists(BT + '/youtube/videos/' + vids[0]), 90000), 'the deletion reached B');
    await sleep(1500);
    await p2.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    assert(await until(async () => await card2() === 0, 15000), 'shown again, B\'s videos page has no card for it');
    await p2.context().close();
    await p.locator(`[data-del][data-body*="${vid}"]`).evaluate(e => e.click());
    const n = await until(() => notice(p), 10000, 150);
    assert(n && n.gone && !n.red && n.buttons.join() === 'OK', 'the video\'s delete opens the "already deleted" notice: ' + JSON.stringify(n));
    await shot(p, 'video-already-deleted');
    if (n) await p.locator('[data-sync-gone] button, [data-sync-delete] button:last-child').first().click();
    assert(await until(async () => await card() === 0, 15000), 'the video\'s card goes');
    assert(lang, 'its language folder: ' + lang);
    await p.context().close();
  }

  console.log('\n== a studio document');
  {
    const docsB = () => fetch(B + '/studio/api/docs').then(r => r.json()).catch(() => null);
    const list = await until(async () => { const j = await docsB(); const d = (j && (j.docs || j)) || []; return Array.isArray(d) && d.length ? d : null; }, 90000);
    if (assert(list && list.length, 'B\'s studio has A\'s documents')) {
      const doc = list[0], id = doc.id, title = doc.title || id;
      const p = await pageOn(B + '/studio/');
      const card = () => p.locator(`a.card[data-id="${id}"]`).count();
      assert(await until(async () => await card() === 1, 15000), 'B\'s library shows ' + title);
      const r = await post(A, '/studio/api/docs/' + encodeURIComponent(id), undefined, 'DELETE');
      assert(r.status === 200 && r.body.ok !== false, 'A deletes it ' + JSON.stringify(r.body).slice(0, 200));
      assert(await until(async () => { const j = await docsB(); const d = (j && (j.docs || j)) || []; return !d.some(x => x.id === id); }, 90000), 'the deletion reached B');
      await sleep(1500);
      await p.locator(`a.card[data-id="${id}"] .card-del`).evaluate(e => e.click());
      const n = await until(() => notice(p), 10000, 150);
      assert(n && n.gone && !n.red && n.buttons.join() === 'OK', 'the document\'s delete opens the "already deleted" notice: ' + JSON.stringify(n));
      await shot(p, 'document-already-deleted');
      if (n) await p.locator('[data-sync-gone] button, [data-sync-delete] button:last-child').first().click();
      // the studio's toast (a0.8.5): the document was already gone -- not "Deleted …", which this page did not do
      const t = await until(async () => { const x = await toastText(p); return x ? x : ''; }, 3000, 100);
      assert(t && /already gone/.test(t) && !/^Deleted/.test(t) && !/error|refused|not found|404/i.test(t),
             'the toast says it was already gone: ' + t);
      assert(await until(async () => await card() === 0, 15000), 'the document\'s card goes');
      await p.context().close();
    }
  }

  console.log('\n== an exercise deck');
  {
    const decksB = () => fetch(B + '/exercises/api/decks').then(r => r.json()).catch(() => null);
    const list = await until(async () => { const j = await decksB(); const d = (j && (j.decks || j)) || []; return Array.isArray(d) && d.length ? d : null; }, 90000);
    if (assert(list && list.length, 'B has A\'s decks')) {
      const d = list[0], path = d.path || (d.folder + '/' + d.slug);
      const p = await pageOn(B + '/exercises/');
      const card = () => p.locator(`article.dk-card[data-path="${path}"]`).count();
      assert(await until(async () => await card() === 1, 15000), 'B\'s decks page shows ' + path);
      const p2 = await pageOn(B + '/exercises/');
      const card2 = () => p2.locator(`article.dk-card[data-path="${path}"]`).count();
      assert(await until(async () => await card2() === 1, 15000), 'and a second tab of it');
      const r = await post(A, '/exercises/api/decks/' + path.split('/').map(encodeURIComponent).join('/'), undefined, 'DELETE');
      assert(r.status === 200 && r.body.ok !== false, 'A deletes it ' + JSON.stringify(r.body).slice(0, 200));
      assert(await until(async () => { const j = await decksB(); const x = (j && (j.decks || j)) || []; return !x.some(e => (e.path || (e.folder + '/' + e.slug)) === path); }, 90000), 'the deletion reached B');
      await sleep(1500);
      await p2.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
      assert(await until(async () => await card2() === 0, 15000), 'shown again, B\'s decks page has no card for it');
      await p2.context().close();
      const del = p.locator(`article.dk-card[data-path="${path}"] [data-act="delete"], article.dk-card[data-path="${path}"] button:has-text("Delete")`).first();
      if (await del.count()) await del.evaluate(e => e.click());
      else console.log('  (no delete button found on the deck card)');
      const n = await until(() => notice(p), 10000, 150);
      assert(n && n.gone && !n.red && n.buttons.join() === 'OK', 'the deck\'s delete opens the "already deleted" notice: ' + JSON.stringify(n));
      await shot(p, 'deck-already-deleted');
      if (n) await p.locator('[data-sync-gone] button, [data-sync-delete] button:last-child').first().click();
      // the decks' own door answers that the deck was already deleted (a0.8.5), and the page says it
      const pageSaid = () => p.evaluate(() => [...document.querySelectorAll('.toast, #toast, #dk-toast, [role=status]')]
        .map(e => e.textContent).join(' '));
      const t = await until(async () => { const x = await pageSaid(); return /already deleted/.test(x) ? x : ''; }, 8000, 100);
      assert(t && !/not found/i.test(t), 'the deck page says it was already deleted: ' + (t || await pageSaid()));
      assert(await until(async () => await card() === 0, 8000), 'the deck\'s card goes');
      await p.context().close();
    }
  }

  console.log('\n== a Words set (its own door: Your words, lib/wordlist.py)');
  {
    const w = (base, what, body) => body ? post(base, '/words/api/' + what, Object.assign({code: 'it', gloss: 'en'}, body))
      : fetch(base + '/words/api/' + what + '?code=it&gloss=en').then(async r => ({status: r.status, body: await r.json().catch(() => ({}))}));
    const made = await w(A, 'set-make', {name: 'Kitchen things'});
    if (made.status === 200 && made.body.id) {
      const sid = made.body.id;
      await post(A, '/settings/api/devices/sync-now', {});
      const onB = await until(async () => ((await w(B, 'sets')).body.sets || []).some(x => x.id === sid), 90000);
      assert(onB, 'the set made on A is on B');
      const del = await w(A, 'set-delete', {id: sid});
      assert(del.status === 200, 'A deletes the set');
      await post(A, '/settings/api/devices/sync-now', {});
      assert(await until(async () => !((await w(B, 'sets')).body.sets || []).some(x => x.id === sid), 90000), 'the deletion reached B');
      const plan = await fetch(B + '/words/api/set-plan?code=it&gloss=en&id=' + encodeURIComponent(sid)).then(async r => ({status: r.status, body: await r.json().catch(() => ({}))}));
      const again = await w(B, 'set-delete', {id: sid});
      note('B\'s Words set door for a set already deleted: set-plan ' + plan.status + ' ' + JSON.stringify(plan.body).slice(0, 160) +
           ' | set-delete ' + again.status + ' ' + JSON.stringify(again.body).slice(0, 160));
    } else note('a set could not be made on A: ' + made.status + ' ' + JSON.stringify(made.body).slice(0, 200));
  }
  assert(!errors.length, 'no page error: ' + errors.join(' | ').slice(0, 300));
} finally {
  await browser.close();
  try { await writer.close(); } catch (_) { /* */ }
  await pair.status;
  if (!Deno.env.get('KEEP')) await Deno.remove(work, {recursive: true}).catch(() => {});
  else console.log('kept', work);
}
console.log(`\n${passed} passed, ${failed.length} failed`);
for (const n of notes) console.log('  NOTE', n);
for (const f of failed) console.log('  FAIL', f);
Deno.exit(failed.length ? 1 : 0);
