// SPDX-License-Identifier: GPL-3.0-or-later
/* THE SIZE OF THE PAGE (lib/pagezoom.js): at 100 % nothing of the browser is touched; at any other size every page fits the
   window, and a script that asks where a thing is, how wide the window is or where the pointer was is told it in the page's own
   px.  What is measured is measured where it is DRAWN (the browser's own boxes), never by the page's numbers alone. */
import { page, ROOT } from '../stage.mjs';

const near = (a, b, tol) => Math.abs(a - b) <= tol, nears = (t, got, want, tol, name) => { const [g, w] = [got, want].map(x => [x].flat()); t.eq(g.map((x, i) => near(x, w[i], tol) ? w[i] : x), w, name); }, NARROW = 'this screen is too narrow for more', WHY = 'this browser cannot zoom the page';
const set = async (t, z) => { const r = await t.see(z => ParsehZoom.set(z), z); await t.settle(); await t.move(300); return r; };
const state = t => t.see(() => { const d = document.documentElement; return {now: ParsehZoom.applied(), chosen: ParsehZoom.get(), factor: ParsehZoom.factor(), root: d.getAttribute('style'), mark: d.getAttribute('data-zoom'), kept: localStorage.getItem('parseh_zoom')}; });
/* the functions and getters it stands in for: how many are the browser's own */
const own = t => t.see(() => { const nat = f => /\[native code\]/.test(Function.prototype.toString.call(f)), get = (o, n) => Object.getOwnPropertyDescriptor(o, n).get, E = Element.prototype;
  return [E.getBoundingClientRect, E.getClientRects, Range.prototype.getBoundingClientRect, get(window, 'innerWidth'), get(window, 'scrollY'), get(window, 'devicePixelRatio'), get(E, 'clientWidth'), get(E, 'scrollTop'), Document.prototype.elementFromPoint,
    get(MouseEvent.prototype, 'clientX'), get(VisualViewport.prototype, 'width'), get(IntersectionObserverEntry.prototype, 'boundingClientRect')].map(nat).filter(Boolean).length; });
const ALL = 12, drawn = (t, sel, n = 0) => t.page.locator(sel).nth(n).boundingBox();

page('at 100 % nothing of the browser is touched', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  t.eq([await state(t), await own(t), await t.count('style[data-parseh-zoom]')], [{now: 100, chosen: 100, factor: 1, root: null, mark: null, kept: null}, ALL, 0], 'no style, no mark, no sheet, and every function the browser’s own');
  t.eq(await t.see(() => ParsehZoom.STEPS), [70, 80, 90, 100, 110, 125, 150, 175, 200], 'the nine sizes');
  t.eq(await set(t, 150), true, 'one is chosen');
  t.eq(await own(t), 0, 'then each of them answers in the page’s px');
  await t.see(() => ParsehZoom.reset()); await t.settle();
  t.eq([await state(t), await own(t)], [{now: 100, chosen: 100, factor: 1, root: null, mark: null, kept: null}, ALL], 'and back at 100 % all of it is as it was');
});
page('the page is its size before its own scripts run', {scene: 'device/every door', form: 'desk', storage: {parseh_zoom: '150'}}, async t => {
  // the first moment the page has a body: nothing of its own has run, and the page is not drawn at another size first
  await t.page.addInitScript(() => { new MutationObserver((_, me) => { if (document.body) { me.disconnect(); window.__early = [!!window.ParsehZoom && ParsehZoom.factor(), document.documentElement.style.zoom]; } }).observe(document, {childList: true, subtree: true}); });
  for (const p of ['/', t.notes.reader]) { await t.open(p); t.eq(await t.see(() => window.__early), [1.5, '1.5'], `${p === '/' ? 'the first page' : 'a book built before the sizes existed'}: at 150 % from its first moment`); }
});

/* ================================================================ in the page's own px */
page('everything a script asks is in the page’s px', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  await t.see(() => { window.__said = []; document.addEventListener('parseh:zoom', e => __said.push(e.detail)); window.__off = ParsehZoom.onChange((z, d) => __said.push([z, d.chosen])); });
  await set(t, 150);
  t.eq(await state(t), {now: 150, chosen: 150, factor: 1.5, root: (await state(t)).root, mark: '150', kept: '150'}, 'the size is in force, marked and kept');
  t.eq((await t.see(() => __said)).map(x => JSON.stringify(x)).sort(), ['[150,150]', '{"zoom":150,"chosen":150,"factor":1.5}'], 'and told once to who listens');
  await t.see(() => { document.body.style.minHeight = '3000px'; const b = document.createElement('div'); b.id = 'zbox'; b.textContent = 'zoom box'; b.style.cssText = 'position:absolute;left:100px;top:700px;width:100px;height:50px;background:#39c;z-index:99999'; document.body.append(b); scrollTo(0, 500); });
  await t.settle();
  const real = await drawn(t, '#zbox');
  nears(t, [real.x, real.y, real.width, real.height], [150, 300, 150, 75], 1, 'the browser draws a box half as big again');
  const m = await t.see(() => { const el = document.getElementById('zbox'), r = el.getBoundingClientRect(), g = document.createRange(), d = document.documentElement; g.selectNodeContents(el);
    return {rect: [r.left, r.top, r.width, r.height], range: g.getBoundingClientRect().left, rects: [el.getClientRects().length, !!el.getClientRects().item(0)], win: [innerWidth, innerHeight], scroll: [scrollX, scrollY, pageYOffset, d.scrollTop], root: [d.clientWidth, d.clientHeight],
      tall: d.scrollHeight - d.offsetHeight, dpr: devicePixelRatio, vv: [visualViewport.width, visualViewport.height], under: [document.elementFromPoint(150, 225).id, document.elementsFromPoint(150, 225)[0].id]}; });
  nears(t, m.rect, [100, 200, 100, 50], 0.5, 'where it is and how big, in the px a style takes');
  nears(t, m.range, 100, 40, 'a stretch of text too'); t.eq(m.rects, [1, true], 'and the list of its boxes is a list');
  nears(t, [...m.win, ...m.root, ...m.vv], [1280 / 1.5, 800 / 1.5, 1280 / 1.5, 800 / 1.5, 1280 / 1.5, 800 / 1.5], 0.6, 'the window’s size, asked three ways');
  nears(t, m.scroll, [0, 500, 500, 500], 0.6, 'how far it is scrolled'); nears(t, m.tall, 0, 2, 'how tall the page is'); t.eq(m.dpr, 1.5, 'how fine the screen is');
  t.eq(m.under, ['zbox', 'zbox'], 'and what is under a point');
  await t.see(() => { window.__c = null; document.addEventListener('click', e => { __c = [e.clientX, e.clientY, e.pageX, e.pageY, e.x, e.y, e.target.id]; }, true); });
  await t.page.mouse.click(real.x + 75, real.y + 37.5);
  const c = await t.see(() => __c);
  t.eq(c && c[6], 'zbox', 'a click lands on what it is made on'); nears(t, c.slice(0, 6), [150, 225, 150, 725, 150, 225], 1, 'and says where');
  await t.see(() => { __off(); __said = []; ParsehZoom.set(125); }); t.eq((await t.see(() => __said)).length, 1, 'who listens no more is told no more');
});
page('a finger says where it is', {scene: 'device/every door', form: 'mobile', open: true, storage: {parseh_zoom: '110'}}, async t => {
  await t.see(() => { document.addEventListener('touchstart', e => { const x = e.touches[0]; window.__at = [x.clientX, x.clientY, x.pageX, x.pageY]; }, true); });
  await t.tapAt(200, 300);
  nears(t, await t.see(() => __at), [200 / 1.1, 300 / 1.1, 200 / 1.1, 300 / 1.1], 1, 'in the page’s px');
});

/* ================================================================ the steps, and a window that has no room */
page('from step to step', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  const walk = (d, n) => t.see(([d, n]) => Array.from({length: n}, () => [ParsehZoom.can(d), ParsehZoom.step(d), ParsehZoom.applied()]), [d, n]);
  t.eq(await walk(1, 6), [[true, true, 110], [true, true, 125], [true, true, 150], [true, true, 175], [true, true, 200], ['this is the largest size', 'this is the largest size', 200]], 'up, to the largest, which says that it is');
  t.eq((await walk(-1, 9)).slice(6), [[true, true, 80], [true, true, 70], ['this is the smallest size', 'this is the smallest size', 70]], 'and down to the smallest');
  t.eq([await t.sideways(), await t.see(() => innerWidth > 1800)], [0, true], 'at 70 % the page has more room, and uses it');
  await set(t, 113); t.eq((await state(t)).now, 110, 'a number between two is the nearest');
  for (const [kept, want] of [['1.5', 100], ['999', 100], ['112', 110], ['abc', 100], ['', 100]]) t.eq(await t.see(v => { localStorage.setItem('parseh_zoom', v); return ParsehZoom.get(); }, kept), want, `"${kept}" kept is ${want} %`);
  const other = v => t.see(v => { v ? localStorage.setItem('parseh_zoom', v) : localStorage.removeItem('parseh_zoom'); dispatchEvent(new StorageEvent('storage', {key: 'parseh_zoom', newValue: v})); }, v);
  await other('125'); await t.settle(); t.eq([(await state(t)).mark, await own(t)], ['125', 0], 'chosen in another tab, this one follows');
  await other(null); await t.settle(); t.eq([(await state(t)).mark, await own(t)], [null, ALL], 'and back');
  await set(t, 175); await t.reload(); t.eq([(await state(t)).now, (await state(t)).mark], [175, '175'], 'and opened again it is what it was');
});
page('a window too narrow is given less, and what was chosen stays chosen', {scene: 'device/every door', form: 'desk', open: true, storage: {parseh_zoom: '200'}}, async t => {
  for (const [w, want] of [[1280, 200], [640, 200], [639, 175], [560, 175], [559, 150], [480, 150], [479, 125], [400, 125], [399, 110], [352, 110], [351, 100], [300, 100]]) {
    await t.resize(w, 800); await t.move(300);
    const s = await state(t); t.eq([s.now, s.chosen, s.kept, s.mark, await t.see(() => ParsehZoom.allowedMax())], [want, 200, '200', want === 100 ? null : String(want), want], `${w} px wide: ${want} %`);
  }
  t.eq([await t.see(() => ParsehZoom.can(1)), await set(t, 150), (await state(t)).kept], [NARROW, NARROW, '200'], 'more is refused in words, and nothing is written');
  await t.resize(1280, 800); await t.move(300); t.eq((await state(t)).now, 200, 'wide again, it is what was chosen');
});
page('a telephone upright and turned', {scene: 'device/every door', form: 'mobile', open: true, storage: {parseh_zoom: '200'}}, async t => {
  t.eq([(await state(t)).now, await t.see(() => [ParsehZoom.can(1), ParsehZoom.can(-1)])], [110, [NARROW, true]], 'upright: 110 % of the 200 chosen, and why no more');
  await t.resize(844, 390); await t.move(300); t.eq((await state(t)).now, 200, 'turned: 200 %');
  await t.resize(390, 844); await t.move(300); t.eq((await state(t)).now, 110, 'and upright again');
  t.eq(await t.see(() => [ParsehZoom.set(125), ParsehZoom.set(110), ParsehZoom.step(-1), ParsehZoom.get()]), [NARROW, true, true, 100], 'a size that fits is taken');
});

/* ================================================================ where it does nothing */
page('a browser that zooms another way, one that keeps nothing, a file, and paper', {scene: 'device/every door', form: 'desk', open: true, storage: {parseh_zoom: '150'}}, async t => {
  const paper = () => t.see(() => [getComputedStyle(document.documentElement).zoom, getComputedStyle(document.documentElement).getPropertyValue('--z').trim()]);
  t.eq(await paper(), ['1.5', '1.5'], 'on the screen');
  await t.page.emulateMedia({media: 'print'}); t.eq(await paper(), ['1', '1'], 'a printed page is at its own size'); await t.page.emulateMedia({media: 'screen'});
  t.eq(await t.see(src => { delete window.ParsehZoom; new Function('location', src)({protocol: 'file:', pathname: '/x.html', href: 'file:///x.html'}); return typeof window.ParsehZoom; }, Deno.readTextFileSync(ROOT + '/lib/pagezoom.js')), 'undefined', 'a page read as a file is left to the browser');
  await t.page.addInitScript(() => { if (sessionStorage.getItem('deaf')) Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('no', 'SecurityError'); }, configurable: true});
    if (sessionStorage.getItem('old')) { const was = Element.prototype.getBoundingClientRect; Element.prototype.getBoundingClientRect = function () { const r = was.call(this), z = this.style && this.style.zoom ? parseFloat(this.style.zoom) : 1; return new DOMRect(r.x / z, r.y / z, r.width / z, r.height / z); }; } });
  await t.see(() => sessionStorage.setItem('old', '1')); await t.reload();
  t.eq([(await state(t)).now, (await state(t)).root, await t.see(() => [ParsehZoom.can(1), ParsehZoom.can(-1), ParsehZoom.set(125)])], [100, null, [WHY, WHY, WHY]], 'one whose zoom is another thing is left alone, and each step says why');
  await t.see(() => { sessionStorage.removeItem('old'); sessionStorage.setItem('deaf', '1'); }); await t.reload();
  t.eq(await t.see(() => [ParsehZoom.set(125), ParsehZoom.get(), ParsehZoom.applied()]), [true, 125, 125], 'one that keeps nothing holds the size while the page is open');
});

/* ================================================================ the lengths of the window (vw, vh …) */
page('every length measured by the window', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  const seen = new Map();
  for (const dir of ['lib', 'markdown/app/static', 'youtube/lib']) for (const e of Deno.readDirSync(ROOT + '/' + dir)) if (/\.(css|js|py)$/.test(e.name))
    for (const m of Deno.readTextFileSync(`${ROOT}/${dir}/${e.name}`).matchAll(/([a-z][a-z-]*)\s*:\s*([^;{}\n]*\d(?:dvh|svh|lvh|vh|dvw|svw|lvw|vw|vmin|vmax)\b[^;{}\n]*)/g)) seen.set(m[1] + ':' + m[2].trim(), [m[1], m[2].trim()]);
  const rules = await t.see(d => { const ok = d.filter(([p, v]) => CSS.supports(p, v)), s = document.createElement('style');
    document.body.innerHTML = ok.map((_, i) => `<div class="u${i}" style="position:absolute;left:0;top:0"></div>`).join('') + '<div class="mq" style="position:absolute"></div><div class="inl" style="position:absolute;width:30vw;height:calc(100vh - 20px)"></div><div class="late" style="position:absolute"></div>';
    s.textContent = ok.map(([p, v], i) => `.u${i}{${p}:${v}}`).join('\n') + '@media (min-width:1px){.mq{width:50vw}}'; document.head.append(s); document.querySelector('.late').style.width = 'min(900px, 40vw)'; return ok; }, [...seen.values()]);
  t.ok(rules.length > 80, 'those Parseh’s own files write were found', rules.length);
  const computed = () => t.see(d => [...d.map(([p], i) => getComputedStyle(document.querySelector('.u' + i)).getPropertyValue(p)), ...['.mq width', '.inl width', '.inl height', '.late width'].map(x => { const [s, p] = x.split(' '); return getComputedStyle(document.querySelector(s))[p]; })], rules);
  await t.resize(800, 600); await t.move(300); const plain = await computed();
  for (const z of [150, 200, 125, 175, 90, 70]) {
    await t.resize(8 * z, 6 * z); await set(t, z);
    const now = await computed(), what = [...rules.map(r => r.join(':')), 'in a @media', 'in a style', 'in a style, the height', 'written by a script'];
    t.eq(plain.map((a, i) => [what[i], a, now[i]]).filter(([, a, b]) => a !== b && !(a.endsWith('px') && b.endsWith('px') && near(parseFloat(a), parseFloat(b), 0.06))).slice(0, 5), [], `at ${z} % each is what it is at 100 % in a window as many times smaller`);
  }
  await t.see(() => ParsehZoom.reset()); await t.resize(800, 600); await t.move(300);
  t.eq((await computed()).map((b, i) => [plain[i], b]).filter(([a, b]) => a !== b), [], 'and at 100 % again they are the browser’s own');
  t.eq(await t.see(() => [...document.styleSheets].flatMap(s => { try { return [...s.cssRules]; } catch (_) { return []; } }).filter(r => /--z\b/.test(r.cssText)).length), 0, 'with no sheet left changed');
});

/* ================================================================ every page, at every size */
const inWindow = t => t.see(() => { const f = ParsehZoom.factor(), W = visualViewport.width * f, H = visualViewport.height * f, out = [];
  for (const e of document.querySelectorAll('body *')) { const c = getComputedStyle(e); if (c.position !== 'fixed' || c.visibility === 'hidden' || c.display === 'none' || !+c.opacity) continue; const r = e.getBoundingClientRect(), [l, x, y, b] = [r.left * f, r.right * f, r.top * f, r.bottom * f];
    if (!r.width || !r.height || x <= 0 || l >= W || b <= 0 || y >= H) continue; if (x > W + 1.5 || l < -1.5 || b > H + 1.5 || y < -1.5) out.push((e.id || e.className || e.tagName) + ' ' + [l, y, x, b].map(Math.round)); }
  return out; });
for (const [form, sizes] of [['desk', [125, 150, 200]], ['mobile', [110]], ['tablet-mouse', [175]]]) for (const k of [0, 1, 2])
  page(`${form}: every page at every size, ${k + 1} of 3`, {scene: 'device/every door', form, refusals: [/timings\.json/]}, async t => {
    for (const p of [...Object.keys(t.notes.doors), '/settings/devices/', '/settings/latex/', t.notes.document, t.notes.document + '/edit'].filter((_, i) => i % 3 === k)) {
      await t.open(p); if (await t.shown('.pf-bar .pf-stay')) await t.press('.pf-bar .pf-stay');
      const at = p.replace(/\/[^/]*[^/a-z_?.-][^/]*(?=\/|$)/g, '/…');
      for (const z of [100, ...sizes]) {
        if (z !== 100) t.eq(await set(t, z), true, `${form} ${at}: ${z} % is taken`);
        const m = await t.see(() => { scrollTo(5000, scrollY); const x = scrollX; scrollTo(0, scrollY); return [x, Math.round(innerWidth * ParsehZoom.factor()), visualViewport.scale]; });
        t.eq([await t.sideways(), m[0], near(m[1], t.size.w, 2), m[2]], [0, 0, true, 1], `${form} ${at}, ${z} %: it fits the window and does not scroll sideways`);
        t.eq(await inWindow(t), [], `${form} ${at}, ${z} %: what is held on the screen is all on it`);
      }
      await t.see(() => ParsehZoom.reset());
    }
  });

/* ================================================================ the line read stays, the cloud stands by its word, the pointer finds its control */
for (const hand of [false, true]) page(`the line read stays where it was${hand ? ', but not under a hand' : ''}`, {scene: 'device/every door', form: 'desk'}, async t => {
  await t.open(t.notes.reader);
  await t.see(() => { scrollBy(0, document.querySelectorAll('.sub')[2].getBoundingClientRect().top - 150); }); await t.settle(); await t.move(500);
  const mark = (await t.page.evaluateHandle(() => document.elementFromPoint(innerWidth / 2, innerHeight * .3))).asElement(), y = async () => (await mark.boundingBox()).y, was = await y();
  if (!hand) { await set(t, 150); nears(t, await y(), was, 2, 'at 150 % the line under the eye is where it was'); await set(t, 100); nears(t, await y(), was, 2, 'and back at 100 %'); }
  await t.see(() => { ParsehZoom.set(150); }); await t.settle();
  if (hand) { await t.page.mouse.move(600, 400); await t.page.mouse.wheel(0, 40); await t.settle(); await t.drawn(); }
  const then = await y();
  await t.see(() => { document.querySelector('main').style.marginTop = '60px'; }); await t.settle(); await t.drawn();
  if (hand) { t.ok(then < was - 10, 'the hand moved the page', {was, then}); nears(t, await y(), then + 90, 3, 'what the page does after that stands: nothing is pulled from under the hand'); }
  else nears(t, await y(), was, 2, 'a page that lays itself out a moment later is put back too');
});
const CLOUDS = [['a book’s word', n => n.reader, 'main .p1 .w', 1, '#cloud', true], ['a video’s word', n => n.player, '#segs .seg .w', 1, '#cloud', true]];
for (const [what, at, ctl] of [['the book', n => n.reader, '#loop'], ['the player', n => n.player, '#follow'], ['a document', n => n.document, '#btn-toc'], ['a deck', n => n.deck, '#btn-study']]) page(`the pointer finds its control: ${what}`, {scene: 'device/every door', form: 'desk'}, async t => {
  await t.open(at(t.notes));
  await t.see(() => { document.addEventListener('mousemove', e => { window.__o = {t: e.target, x: e.clientX, y: e.clientY}; }, true); document.addEventListener('click', e => { window.__h = (e.target.closest('[id]') || {}).id; e.preventDefault(); e.stopImmediatePropagation(); }, true); });
  for (const z of [100, 150, 200]) {
    if (z !== 100) await set(t, z);
    const ids = await t.see(() => { const f = ParsehZoom.factor(); return [...document.querySelectorAll('header button[id], header a[id]')].filter(b => { const r = b.getBoundingClientRect(); return r.width && getComputedStyle(b).visibility !== 'hidden' && !b.disabled && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight; }).map(b => b.id); });
    const wrong = [];
    for (const id of ids) { const b = await drawn(t, '#' + CSS_(id)); await t.page.mouse.move(b.x + b.width / 2, b.y + b.height / 2); if (!await t.see(() => document.elementFromPoint(__o.x, __o.y) === __o.t)) wrong.push(id); }
    t.eq([ids.length > 0, wrong], [true, []], `${z} %: a script that asks what is under the pointer is told what the browser put it over`);
    if (ids.includes(ctl.slice(1))) { const b = await drawn(t, ctl); await t.page.mouse.click(b.x + b.width / 2, b.y + b.height / 2); t.eq(await t.see(() => __h), ctl.slice(1), `${z} %: and a click on ${ctl} is on it`); }
  }
});
const CSS_ = id => id.replace(/([^a-zA-Z0-9_-])/g, '\\$1');

/* the dictionary's sheet, from the foot of the page, and the word it is about */
for (const [form, sizes] of [['mobile', [100, 110]], ['tablet-768', [100, 150, 200]]]) for (const what of ['reader', 'player']) page(`${form}: the dictionary’s sheet over ${what === 'reader' ? 'a book' : 'a video'}`, {scene: 'device/every door', form, mobile: true}, async t => {
  const sel = what === 'reader' ? 'main .p1 .w' : '#segs .seg .w';
  for (const z of sizes) {
    await t.open(t.notes[what]); if (await t.shown('.pf-bar .pf-stay')) await t.press('.pf-bar .pf-stay');
    if (z !== 100) await set(t, z);
    await t.see(s => { const e = [...document.querySelectorAll(s)].pop(), r = e.getBoundingClientRect(); scrollBy(0, r.top - innerHeight * .74); }, sel); await t.settle(); await t.move(500);
    const n = await t.count(sel) - 1, before = await drawn(t, sel, n);
    await t.see(([s, pinned]) => { const all = document.querySelectorAll(s), box = document.createElement('div'); box.textContent = 'an entry for the word'; box.style.cssText = `font-size:14px;height:${Math.round(innerHeight * .45)}px`; Parseh.dictSheet({box, lang: {code: 'en', dir: 'ltr'}, title: 'zoom', anchor: all[all.length - 1], pinned}); }, [sel, what === 'player' ? ['header', '#playerwrap'] : undefined]);
    await t.settle(); await t.move(1200);
    const after = await drawn(t, sel, n), s = await drawn(t, '.m-dsheet'), v = what === 'player' ? await drawn(t, '#playerwrap') : null, top = v ? v.y + v.height : 0, room = s.y - top, need = before.height + 12;
    t.ok(s.y >= -1 && s.y + s.height <= t.size.h + 1, `${z} %: the sheet is on the screen`, s);
    t.eq(await inWindow(t), [], `${z} %: and so is all that is held there`);
    if (room >= need + 8) t.ok(after.y + after.height <= s.y - 4 && after.y >= top - 1, `${z} %: the word is moved clear of it, under what is held at the top`, {after, sheet: s.y, top});
    else if (room < need - 8) nears(t, after.y, before.y, 2, `${z} %: where there is no room for it the page is not moved`);
  }
});
