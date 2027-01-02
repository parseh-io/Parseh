// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP'S TOP EDGE, upright and sideways.  In the app's WebView env(safe-area-inset-*) is 0: the app says how much the
   clock, the notch and the gesture bar take (lib/appbridge.js, setInsets), a moment after the page is drawn, and the page
   makes room at once, ONCE -- and gives it back.  What a script places by hand (the gloss cloud) keeps off it too. */
import { page } from '../stage.mjs';
import { flip, gear, NO_SOUND, row, shut } from '../scenes/reader-hands.mjs';
import { NO_WAVE, youtube } from '../scenes/books-hands.mjs';

const EDGES = {phone: {top: 32, right: 0, bottom: 24, left: 0}, 'phone-sideways': {top: 24, right: 0, bottom: 21, left: 47}};
const NONE = {top: 0, right: 0, bottom: 0, left: 0};
const insets = async (t, e) => { await t.see(e => { ParsehPage.setInsets(e); }, e); await t.settle(); };
/* the bar's foot, its first button's top, and where the page's own begins (the room kept over the text, or the video) */
const top = t => t.see(() => {
  const h = document.querySelector('header:has(.dk-bar), header.dk-bar'), v = document.querySelector('#playerwrap'), b = h.getBoundingClientRect();
  return {from: b.top, foot: b.bottom, button: h.querySelector('.dk-bar-back').getBoundingClientRect().top,
    page: v ? v.getBoundingClientRect().top : document.body.matches('.ae') ? document.querySelector('.split').getBoundingClientRect().top : parseFloat(getComputedStyle(document.body).paddingTop)};
});
const cloudAt = t => t.see(() => { const r = document.querySelector('#cloud').getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, H: innerHeight, W: innerWidth}; });
const inside = (c, roof, e) => c.top >= roof && c.bottom <= c.H - e.bottom && c.left >= e.left && c.right <= c.W - e.right;

for (const [form, edge] of Object.entries(EDGES)) {
  for (const [where, off] of [['a reader (fa)', NO_SOUND], ['a reader (en)', NO_SOUND], ['the player', NO_WAVE], ['the Persian editor', []]])
    page(`the bar as the edges come and go: ${where}, ${form}`, {scene: 'app', form, refusals: [off].flat()}, async t => {
      await t.open(t.notes.at[where]);
      const before = await top(t);
      await insets(t, edge);
      const now = await top(t);
      t.eq([now.from, now.foot - before.foot, now.button - before.button], [0, edge.top, edge.top], 'the bar takes the clock\'s strip once, its buttons under it');
      t.ok(now.page >= now.foot - 0.5 && now.page - before.page === edge.top, 'and the page under it goes down by as much, at once', [before, now]);
      await insets(t, NONE);
      t.eq(await top(t), before, 'the strip gone (a full screen), all is as it was');
    });

  page(`the editor's bar as the keyboard closes, ${form}`, {scene: 'app', form}, async t => {
    await t.open(t.notes.at['the Persian editor']);
    await insets(t, edge);
    const before = await top(t);
    await t.press('#src');
    await t.keyboard(true);
    t.ok(await t.see(() => document.querySelector('#src').getBoundingClientRect().top) >= edge.top, 'the keyboard up, the text is clear of the clock');
    await t.keyboard(false);
    t.eq([await top(t), before.from], [before, 0], 'and closed, the bar is at the top of the screen as before');
  });

  page(`the cloud keeps off the bar and the clock: a book, ${form}`, {scene: 'app', form, refusals: NO_SOUND}, async t => {
    await t.open(t.notes.at['a reader (fa)']);
    await insets(t, edge);
    if (!await t.see(() => document.body.classList.contains('hovermode'))) { await flip(t, 'hover'); await shut(t); }
    const first = 'main .p1 .w[data-c="0"]', later = await t.see(() => `main .p1 .w[data-c="${[...document.querySelectorAll('main .p1 .w[data-c]')].find(e => { const r = e.getBoundingClientRect(); return r.top > innerHeight * 2 && r.right < innerWidth - 130; }).dataset.c}"]`);
    await t.press(first, {scroll: false});
    const c = await cloudAt(t), h = (await top(t)).foot;
    t.ok(h > edge.top && inside(c, h, edge), 'over the first line, it keeps off the bar', [c, h]);
    /* the bar away, a word (not one by the edge, where the floating pencil is) with just too little over it once the clock has its strip */
    await t.see(() => closeCloud());                           // the first one's may lie over it
    await t.press(later);
    await t.see(s => {
      const room = document.querySelector('#cloud').offsetHeight + 22;
      closeCloud(); document.body.classList.add('barhidden');
      scrollBy({top: document.querySelector(s).getBoundingClientRect().top - room, behavior: 'instant'});
    }, later);
    await t.move(400);
    await t.see(() => document.body.classList.add('barhidden'));
    await t.press(later, {scroll: false});
    t.ok(inside(await cloudAt(t), edge.top, edge), 'the bar away, it keeps off the clock', await cloudAt(t));
  });

  page(`the cloud keeps off the clock: a video, ${form}`, {scene: 'app', form, refusals: [NO_WAVE]}, async t => {
    await t.open(t.notes.at['the player']);
    await insets(t, edge);
    /* a phrase with just too little over it, once the clock has its strip */
    const sel = '#segs .seg .w';
    await t.press(sel);
    const chh = await t.see(() => document.querySelector('#cloud').offsetHeight);
    await t.see(([s, y]) => { ParsehPlayer.ungloss(); const w = document.querySelector(s); w.style.cssText = `position:fixed;z-index:60;left:120px;top:${y}px`; }, [sel, chh + 22]);
    await t.press(sel, {scroll: false});
    const c = await cloudAt(t);
    t.ok(c.top >= edge.top, 'where only the clock\'s strip would hold it, it opens under the phrase', c);
  });
}

page('the player\'s bar stays whole as the page goes down, sideways', {scene: 'app', form: 'phone-sideways', refusals: [NO_WAVE]}, async t => {
  await t.open(t.notes.at['the player']);
  await t.press('#segs .seg .w');                              // a hand: the bar folds for nobody else
  await t.see(() => { ParsehPlayer.ungloss(); const s = document.querySelector('#segs'); s.style.minHeight = '2000px'; scrollTo({top: 200, behavior: 'instant'}); });
  await t.move(600);
  const [h, b] = await t.see(() => ['header', 'header .dk-bar'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.top, r.bottom]; }));
  t.ok(b[0] >= h[0] && b[1] <= h[1], 'its buttons go only where its header goes', [h, b]);
});

/* a computer doing it: the job's panel and the sheet share a phone's height */
for (const [what, box] of [['book', '#rgbox'], ['video', '#rgpanel']]) page(`«Gloss a stretch» beside its job, sideways: ${what}`, {scene: 'sending/' + what, form: 'phone-sideways', refusals: [...NO_SOUND, NO_WAVE]}, async t => {
  const edge = EDGES['phone-sideways'];
  await youtube(t); await t.open(t.notes.thing); await insets(t, edge);
  await gear(t); await gear(t, await t.see(s => document.querySelector(s).closest('[data-pg-group]').getAttribute('data-pg-group'), row('gloss-stretch')));
  await t.press(row('gloss-stretch') + ' button');
  if (what === 'book') await t.press('#rgbox .oltree > li.ol-ch > .olr');
  else for (const n of [1, 2]) await t.press(`#segs .seg[data-i="${n}"] .fa`);
  await t.move(1500);
  await t.press('#rgowngo');
  await t.move(1500);
  const [s, p] = await t.see(ss => ss.map(s => { const r = document.querySelector(s).getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left, h: r.height}; }), [box, '.pj-panel']);
  t.ok(s.h >= 170 && s.bottom <= p.top, 'the sheet keeps half the screen, over the job\'s panel', [s, p]);
  t.ok(s.left >= edge.left && p.left >= edge.left, 'and both keep out of the notch', [s, p]);
  await t.press(box === '#rgbox' ? '#rgbox .olr' : '#rgto');
  t.eq(await t.shown(box), true, 'what it holds can still be reached and pressed');
});

/* two computers paired, and the one that would do it silent: which one is asked at the press, in a panel that says what each has */
for (const [what, box] of [['book', '#rgbox'], ['video', '#rgpanel']]) for (const [form, edge] of Object.entries(EDGES)) page(`«Gloss a stretch» while it asks which computer: ${what}, ${form}`, {scene: `sending/${what}, two computers, one silent`, form, refusals: [...NO_SOUND, NO_WAVE, /glossjob\/start$/]}, async t => {
  await youtube(t); await t.open(t.notes.thing); await insets(t, edge);
  await gear(t); await gear(t, await t.see(s => document.querySelector(s).closest('[data-pg-group]').getAttribute('data-pg-group'), row('gloss-stretch')));
  await t.press(row('gloss-stretch') + ' button');
  if (what === 'book') await t.press('#rgbox .oltree > li.ol-ch > .olr');
  else for (const n of [1, 2]) await t.press(`#segs .seg[data-i="${n}"] .fa`);
  await t.move(1500);
  await t.press('#rgowngo');
  await t.move(1500);
  const look = () => t.see(s => [s, '.pj-panel'].map(s => { const e = document.querySelector(s), r = e.getBoundingClientRect(); return {top: r.top, bottom: r.bottom, h: r.height, more: e.scrollHeight - e.clientHeight}; }), box);
  const [s, p] = await look(), H = t.size.h;
  t.ok(s.h >= 140 && s.bottom <= p.top && s.top >= (form === 'phone' ? edge.top : 0), 'the sheet keeps what it takes to be used, above the question', [s, p]);
  t.ok(p.h <= H * .46 && p.bottom <= H - edge.bottom, 'the question never takes half the screen', p);
  /* each of its buttons, and the last of what it says, is come to by scrolling inside it */
  const reached = await t.see(() => { const p = document.querySelector('.pj-panel'), box = p.getBoundingClientRect(); return [...p.querySelectorAll('button,li')].map(e => { e.scrollIntoView({block: 'nearest'}); const r = e.getBoundingClientRect(); return r.top >= box.top - 1 && r.bottom <= box.bottom + 1; }); });
  t.eq(reached, [true, true, true, true, true], 'what each computer has and the three buttons can all be read and pressed');
  await t.see(() => { document.querySelector('.pj-panel').scrollTop = 0; });
  if (form === 'phone-sideways') t.eq(await t.see(() => { const p = document.querySelector('.pj-panel'), b = p.getBoundingClientRect().bottom; return [...p.querySelectorAll('button')].every(e => e.getBoundingClientRect().bottom <= b); }), true, 'and sideways the buttons are there before any scrolling');
  await t.press(box === '#rgbox' ? '#rgbox .olr' : '#rgto');
  await t.press('.pj-panel .pj-row button:last-child');
  t.eq([await t.count('.pj-panel'), await t.shown(box)], [0, true], '«Not now» closes the question, and the sheet is still there');
});

/* THE CLOUD AT EVERY ZOOM, wherever its phrase stands: between the clock and the gesture bar, its foot no less than its head.
   A built reader travels by sync (lib/syncbuilds.py), so it meets a parseh.js older than itself too, one with no holdIn: there 8px are
   kept off each edge, and 200 % sideways has not that much to spare */
for (const [form, edge] of Object.entries(EDGES)) for (const [what, where, sel, off] of [['a video', 'the player', '#segs .seg .w', [NO_WAVE]], ['a book', 'a reader (fa)', 'main .p1 .w[data-c="0"]', NO_SOUND], ['a book on an older Parseh', 'a reader (fa)', 'main .p1 .w[data-c="0"]', NO_SOUND]])
  page(`the cloud inside the screen at every zoom: ${what}, ${form}`, {scene: 'app', form, refusals: [off].flat()}, async t => {
    await t.open(t.notes.at[where]);
    await insets(t, edge);
    const older = what === 'a book on an older Parseh'; if (older) await t.see(() => { delete Parseh.holdIn; });
    if (what !== 'a video' && !await t.see(() => document.body.classList.contains('hovermode'))) { await flip(t, 'hover'); await shut(t); }
    const zooms = await t.see(() => ParsehZoom.STEPS.filter(z => z <= ParsehZoom.allowedMax()));
    t.eq(zooms.at(-1), form === 'phone' ? 110 : 200, 'up to the largest this width takes');
    for (const zoom of zooms.filter(z => !older || z < 200)) {
      const out = await t.see(([s, zoom, e]) => {
        ParsehZoom.set(zoom);
        const w = document.querySelector(s), c = document.querySelector('#cloud'), de = document.documentElement, bad = [];
        const close = () => window.ParsehPlayer ? ParsehPlayer.ungloss() : closeCloud();
        for (let k = 0; k <= 10; k++) {
          close();
          const H = de.clientHeight, W = de.clientWidth, y = e.top + (H - e.top - e.bottom - 24) * k / 10;
          w.style.cssText = `position:fixed;z-index:60;left:${W / 2}px;top:${y}px`;
          w.click();
          const r = c.getBoundingClientRect();
          if (c.hidden || r.top < e.top || r.bottom > H - e.bottom || r.left < e.left || r.right > W - e.right)
            bad.push({phrase: Math.round(y), from: Math.round(r.top), to: Math.round(r.bottom), clock: e.top, bar: H - e.bottom});
        }
        close(); w.style.cssText = '';
        return bad;
      }, [sel, zoom, edge]);
      t.eq(out, [], `${zoom} %: all of it between the clock and the gesture bar`);
    }
  });
