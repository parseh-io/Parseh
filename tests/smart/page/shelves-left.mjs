// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE THAT IS BEING LEFT DOES NOT LOAD ITSELF AGAIN (lib/pagezoom.js).  A browser gives way to the load begun LAST: a shelf that found itself
   changed when it was shown again (lib/parseh.js, lib/make_index.py) and drew itself anew took the place of the page a link had just been
   pressed for, and the press was lost.  Here the shelf hears that it changed while the page pressed for is on its way. */
import { page } from '../stage.mjs';

const SHELF = [['/youtube/', 'desk', 'videos', '/settings/'], ['/books/', 'desk', 'books', '/settings/'], ['/m/videos/', 'mobile', 'videos', '/m/books/'], ['/m/books/', 'mobile', 'books', '/m/videos/']];
const where = t => t.see(() => location.pathname.replace(/index\.html$/, ''));
/* one's own link, so that every shelf has the same: pressed by a finger or a pointer as any other */
const link = (t, to) => t.see(to => { const a = document.createElement('a'); a.id = 'away'; a.href = to; a.textContent = 'elsewhere'; a.style.cssText = 'position:fixed;left:90px;top:300px;z-index:99999;padding:20px;background:#fff'; document.body.append(a); }, to);
const shown = t => t.see(() => { document.dispatchEvent(new Event('visibilitychange')); });
/* the same page still, or one loaded since */
const mark = t => t.see(() => { window.before = 1; }), same = t => t.see(() => !!window.before);

/* `then` is done in the page as the first thing after the press on the link has begun its load: the page pressed for is not here yet, it is
   still being asked for.  (A page being left answers no question put to it, so what is to happen is laid in it before.) */
const after = (t, then) => t.see(then => { const c = new MessageChannel(); c.port1.onmessage = () => (0, eval)(then); document.querySelector('#away').addEventListener('click', () => c.port2.postMessage(0), {once: true}); }, then);

for (const [at, form, kind, to] of SHELF) for (const asksFirst of [true, false]) page(`left while it is drawn again: ${at}, ${asksFirst ? 'the shelf asks, then the link is pressed' : 'the link is pressed, then the shelf asks'}`, {scene: 'shelves/two computers', form}, async t => {
  await t.open(at); await t.move(1500);
  t.eq(await t.later(`deleted there: ${kind} 0`), [200, false], `one of the ${kind} is deleted on the other computer, and with a sync here`);
  await link(t, to);
  // the server's own answer, in the page's hands before the press, and given to the shelf when `hear` is called
  await t.see(async door => { const f = window.fetch, mine = await (await f(door)).json(), heard = new Promise(go => { window.hear = go; });
    window.asked = 0; window.fetch = (u, o) => String(u).includes(door.split('?')[0]) ? (window.asked++, Promise.resolve({ok: true, json: () => heard.then(() => mine)})) : f(u, o); }, kind === 'books' && form === 'desk' ? '/books/__glossing' : '/api/shelf-stamp?kind=' + kind);
  if (asksFirst) { await shown(t); t.eq(await t.see(() => asked), 1, 'the shelf, shown again, asks whether it changed'); }
  await after(t, (asksFirst ? '' : "document.dispatchEvent(new Event('visibilitychange'));") + 'hear()');
  await t.press('#away');
  t.eq(await where(t), to, 'it hears that it did while the page pressed for is on its way: that page comes');
});

page('a file saved is not a page left', {scene: 'shelves/two computers', form: 'desk'}, async t => {
  await t.open('/youtube/'); await t.move(1500);
  await link(t, '/settings/api/skills/download?name=parseh-gloss');
  await mark(t);
  await t.press('#away'); await t.move(500);
  t.eq([await where(t), await same(t)], ['/youtube/', true], 'a link that gives a file leaves the page where it is');
  await t.later('deleted there: videos 0');
  await t.see(() => document.querySelector('#away').removeAttribute('href'));
  await t.press('#away');
  await shown(t); await t.move(2000);
  t.eq(await same(t), false, 'pressed again anywhere, it draws itself anew when it finds itself changed');
});

/* the places that reload when a job of theirs ends are many (a card deleted, a reader built, a film fetched): what holds for one holds for all */
page('any reload of the page\'s own gives way, and only then', {scene: 'shelves/two computers', form: 'mobile'}, async t => {
  await t.open('/m/videos/'); await t.move(1500);
  await link(t, '/m/books/'); await after(t, 'location.reload(); location.reload()');
  await t.press('#away');
  t.eq(await where(t), '/m/books/', 'reloaded twice by its own code in the instant after the press, the page pressed for still comes');
  await t.move(1500);
  await link(t, '#part'); await after(t, 'location.reload()');
  await mark(t);
  await t.press('#away'); await t.move(500);
  t.eq([await where(t), await same(t)], ['/m/books/', false], 'a link to a place in the same page leaves nothing: the reload is made');
});
