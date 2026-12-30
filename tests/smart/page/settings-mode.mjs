// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TWO INTERFACES (docs/mobile.md; lib/parseh.js Parseh.mode): the browser's and the mobile one, chosen at the top of the
   first page, kept on the device and told to the server in a cookie; and that first page in both. */
import { page } from '../stage.mjs';
import { faint } from './app-looks.mjs';

const MOBILE = '.m-bar [data-parseh-mode=mobile], .parseh-bar:not(.m-bar) [data-parseh-mode=mobile]', BROWSER = '.m-bar [data-parseh-mode=browser], .parseh-bar:not(.m-bar) [data-parseh-mode=browser]';
/* a browser that was never here */
const forget = async t => { await t.see(() => { localStorage.removeItem('parseh_mode'); document.cookie = 'parseh_mode=; Path=/; Max-Age=0'; }); await t.reload(); };
/* which of the two is on the screen, and what is kept */
const now = t => t.see(() => { const on = w => [...new Set([...document.querySelectorAll(`[data-layout=${w}]`)].map(e => e.getClientRects().length > 0))];
  return {mode: document.documentElement.getAttribute('data-mode'), browser: on('browser'), mobile: on('mobile'), kept: localStorage.getItem('parseh_mode'), cookie: (/parseh_mode=(\w+)/.exec(document.cookie) || [])[1],
    pressed: [...document.querySelectorAll('[data-parseh-mode]')].filter(b => b.getClientRects().length).map(b => b.getAttribute('data-parseh-mode') + ' ' + b.getAttribute('aria-pressed'))}; });
const IS = {browser: {mode: 'browser', browser: [true], mobile: [false], kept: 'browser', cookie: 'browser', pressed: ['browser true', 'mobile false']},
            mobile: {mode: 'mobile', browser: [false], mobile: [true], kept: 'mobile', cookie: 'mobile', pressed: ['browser false', 'mobile true']}};
const tappable = t => t.see(() => [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden')
  .map(e => e.getAttribute('href') || e.getAttribute('data-parseh-mode') || (e.hasAttribute('data-pick') ? 'chip' : e.hasAttribute('data-parseh-theme') ? 'theme' : e.hasAttribute('data-parseh-stop') ? 'stop' : e.classList.contains('px-ask') ? 'explain' : e.id || e.textContent.trim())));
const DOORS = ['/books/', '/youtube/', '/texts/', '/words/', '/dictionary/', '/studio/', '/exercises/', '/later/'];

for (const form of ['mobile', 'desk']) page(`the two interfaces of the first page: ${form}`, {scene: 'device/every door', form, open: true}, async t => {
  await forget(t); t.eq(await now(t), {...IS.browser, kept: null}, 'nothing chosen, it is the browser’s, and says so');
  const was = await tappable(t);
  t.eq([...DOORS, '/anki/sync/', '/clips/', '/settings/reading-help/', 'stop', '/guide/'].filter(d => !was.includes(d)), [], 'its doors, the tray, Anki and the stop button');
  await t.press(MOBILE);
  t.eq(await now(t), IS.mobile, 'Mobile chosen, the other is there at once, and the choice is kept and told');
  t.eq(await t.see(() => { const e = document.activeElement; return [e.getAttribute('data-parseh-mode'), !!e.closest('.m-bar')]; }), ['mobile', true], 'the focus is on the same button of the bar now on the screen');
  const has = await tappable(t);
  t.eq(has.filter(x => x !== 'explain' && x !== 'chip'), ['/', 'browser', 'mobile', 'theme', ...DOORS, '/guide/', '/m/install/', '/licences/', 'https://github.com/parseh-io/Parseh', 'https://parseh.io/', 'https://imbrunoursino.net/'],
    'and all there is to press: nothing that manages the computer');
  t.eq(await t.see(() => [...document.querySelectorAll('.addr, .foot')].filter(e => e.getClientRects().length).length), 0, 'nor its address');
  t.eq([await t.sideways(), await t.small('.m-bar a, .m-bar button, .hub-mobile a.m-door', 44)], [0, []], 'it fits the screen, and each takes a finger');
  t.eq(await t.see(() => [...document.querySelectorAll('.hub-mobile a.m-door')].filter(a => { a.scrollIntoView({block: 'center'}); const r = a.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.height < 48 || !a.contains(e); }).map(a => a.getAttribute('href'))), [], 'every door is 48 px high, with nothing over it');
  t.eq(await t.see(() => [...document.querySelectorAll('.hub-mobile a.m-door')].map(a => [a.getAttribute('href'), [...a.querySelectorAll('.tag')].filter(x => !/^(\d+ |nothing marked yet$)/.test(x.textContent)).length, a.querySelectorAll('.tag').length > 0]).filter(([h, bad, any]) => bad || !any && !['/guide/', '/m/install/', '/texts/', '/dictionary/', '/words/'].includes(h))), [], 'a shelf says how many it has');
  if (form === 'desk') { const r = await t.box('main.hub'); t.eq([r.w <= 900, Math.abs(r.left - (1280 - r.right)) <= 1], [true, true], 'on a wide screen it is a column in the middle'); }
  await t.reload(); t.eq(await now(t), IS.mobile, 'opened again it is the one chosen');
  // where a door goes, and the way back
  for (const [door, to] of [['/books/', '/m/books/'], ['/youtube/', '/m/videos/']]) {
    await t.press(`.hub-mobile a.m-door[href="${door}"]`);
    t.eq([new URL(t.page.url()).pathname, (await now(t)).mode, (await tappable(t)).includes('stop')], [to, 'mobile', false], `${door} opens the mobile shelf`);
    await t.press('.m-bar a.home, .dk-bar [data-dk-bar-item=home]'); t.eq((await now(t)).mobile, [true], 'and home is here');
  }
  await t.press(BROWSER);
  t.eq([await now(t), await tappable(t)], [IS.browser, was], 'Browser chosen, everything is as it was');
  t.eq(await t.see(() => [document.querySelectorAll('[data-parseh-href]').length, document.querySelector('.hub-mobile a.m-door:nth-child(2)').getAttribute('href')]), [0, '/youtube/'], 'each door with its own address');
});
page('the choice, at its edges', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  await t.see(() => { window.heard = []; window.off = Parseh.mode.onChange(m => heard.push(m)); Parseh.mode.set('mobile'); Parseh.mode.set('mobile'); Parseh.mode.set('tablet'); });
  t.eq(await t.see(() => [Parseh.mode.get(), Parseh.mode.isMobile(), heard]), ['mobile', true, ['mobile']], 'who listens is told once; what is no interface is none');
  await t.see(() => { localStorage.setItem('parseh_mode', 'browser'); dispatchEvent(new StorageEvent('storage', {key: 'parseh_mode', newValue: 'browser'})); }); await t.settle();
  t.eq([(await now(t)).browser, await t.see(() => heard)], [[true], ['mobile', 'browser']], 'chosen in another tab, this one follows');
  await t.see(() => { off(); Parseh.mode.set('mobile'); }); t.eq(await t.see(() => heard.length), 2, 'who listens no more hears no more');
  await t.see(() => localStorage.removeItem('parseh_mode')); await t.reload(); t.eq((await now(t)).mode, 'mobile', 'the browser’s own memory emptied, the cookie answers');
  await forget(t); t.eq([(await now(t)).mode, (await now(t)).cookie], ['browser', 'browser'], 'and with neither it is the browser’s');
  const [c] = (await t.page.context().cookies()).filter(c => c.name === 'parseh_mode');
  t.eq([c.path, c.sameSite, c.expires > 1768467600 + 300 * 86400], ['/', 'Lax', true], 'the cookie is every page’s, for a year');
});
page('where a link goes in the mobile interface', {scene: 'device/every door', form: 'mobile', open: true}, async t => {
  t.eq(await t.see(() => ['/books/?x=1#y', '/books/index.html', '/books/persian/mini-fa/reader/index.html#par-1', '/youtube/?q=1#t', location.origin + '/youtube/', '/exercises/deck/persian/words/study', '/lookup/', '/studio/?x=1#y', 'https://example.org/books/'].map(Parseh.mode.route)),
    ['/m/books/?x=1#y', '/m/books/', '/books/persian/mini-fa/reader/#par-1', '/m/videos/?q=1#t', '/m/videos/', '/exercises/deck/persian/words/study', '/lookup/', '/studio/?x=1#y', 'https://example.org/books/'], 'to the page’s mobile version where it has one of its own');
  await t.see(() => { const b = document.createElement('div'); b.id = 'links'; b.innerHTML = '<a id=l1 href="/books/?q=1#t">1</a> <a id=l2 href="/books/" download>2</a> <a id=l3 href="/books/" data-no-route>3</a> <a id=l4 href="#top">4</a> <a id=l5 href="https://example.org/books/">5</a>'; document.querySelector('.hub-mobile').append(b); });
  const after = (id, type) => t.see(([id, type]) => { const a = document.getElementById(id), stop = e => e.preventDefault(); document.addEventListener(type, stop); a.dispatchEvent(new MouseEvent(type, {bubbles: true, cancelable: true, button: {click: 0, auxclick: 1, contextmenu: 2}[type]})); document.removeEventListener(type, stop);
    const r = [a.getAttribute('href'), a.getAttribute('data-parseh-href')]; Parseh.mode.set('browser'); Parseh.mode.set('mobile'); return [...r, a.getAttribute('href')]; }, [id, type]);
  for (const type of ['click', 'auxclick', 'contextmenu']) t.eq(await after('l1', type), ['/m/books/?q=1#t', '/books/?q=1#t', '/books/?q=1#t'], `${type}: the mobile address, its question and place kept; and its own again in the browser’s interface`);
  for (const id of ['l2', 'l3', 'l4', 'l5']) t.eq((await after(id, 'click'))[1], null, `never ${{l2: 'a download', l3: 'one that says no', l4: 'a place on the page', l5: 'another site’s'}[id]}`);
  await t.see(() => Parseh.mode.set('browser')); t.eq(await t.see(() => { const a = document.getElementById('l1'), stop = e => e.preventDefault(); document.addEventListener('click', stop); a.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true})); document.removeEventListener('click', stop); return a.getAttribute('href'); }), '/books/?q=1#t', 'in the browser’s interface none is changed');
});

/* ================================================================ the first page's row of languages, and its bar */
page('the row of languages, for a finger', {scene: 'device/every door', form: 'mobile', open: true, mobile: true}, async t => {
  const row = () => t.see(() => { const r = document.querySelector('.m-langs'), c = getComputedStyle(r), b = r.getBoundingClientRect(), on = r.querySelector('.chip.on'), o = on.getBoundingClientRect(), all = [...r.querySelectorAll('.chip')].map(x => x.getBoundingClientRect());
    return {n: all.length, rows: new Set(all.map(x => Math.round(x.top))).size, low: Math.min(...all.map(x => x.height)) >= 48, more: r.scrollWidth > r.clientWidth, on: on.dataset.pick, seen: o.left >= b.left + parseFloat(c.paddingLeft) - .5 && o.right <= b.right - parseFloat(c.paddingRight) + .5, y: scrollY}; });
  const first = await row(), n = first.n;
  t.ok(n > 4, 'a chip for each language there is something in, and one for all', n); t.eq([first.rows, first.low, first.more, first.on], [1, true, true, 'all'], 'one row, 48 px high, that scrolls');
  const tag = () => t.text('.hub-mobile a.m-door[href="/studio/"] .tag'), all = await tag();
  await t.press('.m-langs .chip[data-pick=ja]'); t.ok(await tag() !== all, 'Japanese chosen, the doors count what is in it', [all, await tag()]);
  await t.press('.m-langs .chip[data-pick=all]'); t.eq(await tag(), all, 'and all of it again');
  const last = await t.see(() => { const l = [...document.querySelectorAll('.m-langs .chip')].pop().dataset.pick; Parseh.lang.set(l); scrollTo(0, 0); return l; });
  const counts = t.holdAnswer(/GET \/__hub\/counts/); await t.page.reload({waitUntil: 'commit'}); await t.drawn();
  t.eq([await t.shown('.hub-mobile a.m-door[href="/studio/"]'), await t.count('.m-langs .chip')], [true, 0], 'the doors are there before the counts have come'); await counts.go(); counts.open = false; await t.settle();
  let r = await row(); t.eq([r.on, r.seen, r.y], [last, true, 0], 'opened again with the last chosen, its chip is in view and the page has not moved');
  await t.press(BROWSER); await t.press(MOBILE); r = await row(); t.eq([r.on, r.seen], [last, true], 'and after a visit to the other interface');
  const edge = await t.see(() => { const w = document.querySelector('.m-langs'); w.scrollLeft = 0; const b = w.getBoundingClientRect(), p = parseFloat(getComputedStyle(w).paddingRight), c = [...w.querySelectorAll('.chip')].find(c => { const q = c.getBoundingClientRect(); return q.left < b.right - p && q.right > b.right - p; }); return c && c.dataset.pick; });
  if (edge) { await t.see(e => document.querySelector(`.m-langs .chip[data-pick="${e}"]`).click(), edge); await t.settle(); await t.move(600); r = await row(); t.eq([r.on, r.seen], [edge, true], 'one half past the edge is brought into view when it is chosen'); }
});
page('the row of languages, for a mouse', {scene: 'device/every door', form: 'desk', open: true, mobile: true}, async t => {
  const m = await t.see(() => { const r = document.querySelector('.m-langs'); return [r.scrollWidth <= r.clientWidth, [...r.querySelectorAll('.chip')].map(c => c.dataset.pick)]; });
  t.eq(m[0], true, 'nothing past the edge: a mouse cannot swipe');
  const missed = []; for (const p of m[1]) { await t.press(`.m-langs .chip[data-pick="${p}"]`); if (await t.see(() => Parseh.lang.get()) !== p) missed.push(p); }
  t.eq(missed, [], 'a click chooses each');
});
page('the bar on the narrowest screens', {scene: 'device/every door', form: 'mobile', open: true}, async t => {
  const bar = q => t.see(q => { const b = document.querySelector(q), kids = [...b.children].filter(c => c.getClientRects().length && !c.classList.contains('sp')), c = [...b.querySelectorAll('a, button')].filter(x => x.getClientRects().length).map(x => x.getBoundingClientRect());
    return {rows: new Set(kids.map(k => { const r = k.getBoundingClientRect(); return Math.round(r.top + r.height / 2); })).size, in: c.filter(r => r.left < 0 || r.right > document.documentElement.clientWidth).length === 0, low: Math.round(Math.min(...c.map(r => Math.min(r.width, r.height))))}; }, q);
  for (const w of [320, 340, 360, 390, 430]) {
    await t.resize(w, 800); await t.see(() => Parseh.mode.set('browser')); await t.settle();
    const b = await bar('.parseh-bar:not(.m-bar)'); t.eq([b.rows <= (w < 340 ? 2 : 1), b.in], [true, true], `${w} px, the browser’s: ${w < 340 ? 'two rows at most' : 'one row'}, all on the screen`);
    if (w === 320) t.eq([await t.page.locator('.parseh-bar:not(.m-bar)').getByRole('button', {name: /stop/}).count(), await t.page.locator('.parseh-bar:not(.m-bar)').getByRole('link', {name: /Parseh/}).count()], [1, 1], 'what has no word there still has its name');
    await t.see(() => Parseh.mode.set('mobile')); await t.settle();
    const m = await bar('.m-bar'); t.eq([m.rows, m.in, m.low >= 48], [1, true, true], `${w} px, the mobile one: one row, each control 48 px`);
  }
});
/* ================================================================ what it is drawn with */
page('the name is set in its own face', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  await t.cdp.send('DOM.enable'); await t.cdp.send('CSS.enable');
  const paints = async sel => { const {root} = await t.cdp.send('DOM.getDocument', {depth: 0}), {nodeId} = await t.cdp.send('DOM.querySelector', {nodeId: root.nodeId, selector: sel}); return (await t.cdp.send('CSS.getPlatformFontsForNode', {nodeId})).fonts.map(f => f.familyName); };
  for (const [mode, bar, title, was] of [['browser', '.parseh-bar:not(.m-bar)', '.hub-browser .brand .lat', 15], ['mobile', '.m-bar', '.hub-mobile .m-brand .lat', 16]]) {
    await t.see(m => Parseh.mode.set(m), mode); await t.settle();
    t.eq([await paints(`${bar} .home .word`), await paints(title), (await paints(`${bar} .home .glyph`)).includes('TeX Gyre Chorus')], [['TeX Gyre Chorus'], ['TeX Gyre Chorus'], false], `${mode}: painted so in the bar and in the title, and the letter beside it is not`);
    const high = () => t.see(q => Math.round(document.querySelector(q).getBoundingClientRect().height), bar), h = await high();
    await t.page.addStyleTag({content: `${bar} .home{font:600 ${was}px/1.5 system-ui,sans-serif!important}`}); t.eq(await high(), h, `${mode}: and the bar is no higher for it`);
  }
});
/* ================================================================ what a person sees while it opens, scrolls and changes */
page('the interface is known before the page is drawn', {scene: 'device/every door', form: 'mobile', open: true}, async t => {
  await t.page.addInitScript(() => { new MutationObserver((_, o) => { if (!document.body) return; window.__first = document.documentElement.getAttribute('data-mode'); o.disconnect(); }).observe(document, {childList: true, subtree: true}); });
  await forget(t); t.eq(await t.see(() => window.__first), 'browser', 'nothing chosen: the browser’s, when <body> is first there');
  await t.press(MOBILE); await t.reload(); t.eq(await t.see(() => window.__first), 'mobile', 'the mobile one chosen: it');
  await t.see(() => localStorage.removeItem('parseh_mode')); await t.reload(); t.eq(await t.see(() => window.__first), 'mobile', 'and from the cookie alone');
});
page('the bar goes as the first page is read, and comes back', {scene: 'device/every door', form: 'mobile', open: true}, async t => {
  await t.resize(390, 520);
  for (const [mode, bar] of [['browser', '.parseh-bar:not(.m-bar)'], ['mobile', '.m-bar']]) {
    await t.see(m => { Parseh.mode.set(m); scrollTo(0, 0); }, mode); await t.settle(); await t.move(500);
    const low = () => t.see(q => Math.round(document.querySelector(q).getBoundingClientRect().bottom), bar);
    t.eq(await t.see(() => document.documentElement.scrollHeight > innerHeight + 120), true, `${mode}: there is more of it than the screen`);
    await t.page.mouse.move(195, 300);
    for (let i = 0; i < 6; i++) { await t.page.mouse.wheel(0, 60); await t.move(60); }
    await t.move(600); await t.settle(); t.ok(await low() <= 0, `${mode}: scrolled down, the bar is off the screen`, await low());
    await t.page.mouse.wheel(0, -40); await t.move(600); await t.settle(); t.ok(await low() > 40, `${mode}: the smallest move up brings it back`, await low());
  }
});
page('the mobile first page can be read in every theme', {scene: 'device/every door', form: 'mobile', open: true, mobile: true}, async t => {
  await t.see(() => Parseh.mode.set('mobile')); await t.settle();
  for (const theme of ['light', 'dark', 'sepia']) {
    const f = await faint(t, theme, '.hub-mobile .m-dname, .hub-mobile .m-dwhat, .hub-mobile .m-dfa, .hub-mobile .tag, .hub-mobile .chip, .m-brand .fa, .m-brand .lat, .m-tagline, .m-bar .home, .m-bar button, .hub-mobile .m-by a');
    t.eq(f.out, [], theme); t.ok(f.of > 20, `${theme}: its words were read`, f.of);
  }
});
page('a page with a new mobile version, and one that is not mobile', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  const door = '.hub-mobile a.m-door[href="/youtube/"]', known = () => t.see(() => Parseh.mode.pages.unshift({match: /^\/youtube\/$/, to: '/clips/'}));
  const places = () => t.see(() => [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [e.tagName, r.left, r.top, r.width, r.height, getComputedStyle(e).color].join(' '); }));
  const was = await places();
  await t.press(MOBILE); await known();
  t.eq(await t.see(() => ['/youtube/?q=1#t', location.origin + '/youtube/', 'https://example.org/youtube/'].map(Parseh.mode.route)), ['/clips/?q=1#t', '/clips/', 'https://example.org/youtube/'], 'its links go there, question and place kept; another site’s do not');
  // (what the browser is about to open: the stage gives no page to a tab opened so)
  await t.see(() => addEventListener('click', e => { window.told = [e.ctrlKey, e.target.closest('a').getAttribute('href'), e.defaultPrevented]; e.preventDefault(); }, {once: true}));
  await t.page.locator(door).click({modifiers: ['Control']}); await t.settle();
  t.eq(await t.see(() => told), [true, '/clips/', false], 'with Ctrl the browser is left to open it in a new tab');
  t.eq(await t.see(() => document.querySelector('.hub-mobile a[href="/clips/"]').getAttribute('data-parseh-href')), '/youtube/', 'the door keeps its own address beside it');
  await t.press(BROWSER); await t.page.mouse.move(1, 1); await t.see(() => { scrollTo(0, 0); document.activeElement.blur(); }); await t.settle();
  t.eq(await places(), was, 'and in the browser’s interface everything stands where it stood');
  await t.press(MOBILE); await t.press('.hub-mobile a.m-door:is([href="/youtube/"], [href="/clips/"])'); t.eq(new URL(t.page.url()).pathname, '/clips/', 'pressed, the door leads there');
  t.eq(await t.see(() => { const a = Object.assign(document.createElement('a'), {href: '/books/'}), stop = e => e.preventDefault(); document.body.append(a); addEventListener('click', stop); a.click(); removeEventListener('click', stop); return [Parseh.mode.get(), a.getAttribute('href'), ...['/books/'].map(Parseh.mode.route)]; }),
    ['mobile', '/books/', '/m/books/'], 'a page that is not a mobile one changes none of its links');
});
