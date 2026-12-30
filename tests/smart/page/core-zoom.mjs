// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PAGE ZOOM ON A PAGE (lib/pagezoom.js), and which pages have it.  The rules: fn/core-zoom.mjs. */
import { page } from '../stage.mjs';

const HUB = {scene: 'core/working, hub', open: true};
/* an element given this style by a script, and what the page makes of it */
const made = async (t, css) => { await t.see(css => { const e = document.createElement('i'); e.id = 'probe'; e.style.cssText = css; document.body.append(e); }, css); await t.drawn();
  const v = await t.see(() => { const e = document.getElementById('probe'), v = e.getAttribute('style'); e.remove(); return v; }); return v; };

page('zoom: at its own size nothing is touched', HUB, async t => {
  t.eq(await t.see(() => [document.documentElement.getAttribute('data-zoom'), document.documentElement.style.zoom, /native code/.test(Element.prototype.getBoundingClientRect), document.querySelectorAll('[data-parseh-zoom]').length]),
    [null, '', true, 0], 'no mark, no style, the browser\'s own measures');
  t.eq(await made(t, 'width: 50vw'), 'width: 50vw;', 'and a length of the window is left as written');
});
page('zoom: a step, and back', HUB, async t => {
  const rect = () => t.see(() => { const e = document.createElement('div'); e.style.cssText = 'position:fixed;left:40px;top:30px;width:100px;height:50px'; document.body.append(e); const r = e.getBoundingClientRect(); e.remove(); return [r.left, r.top, r.width, r.height].map(Math.round); });
  const wide = await t.see(() => innerWidth);
  t.eq(await t.see(() => ParsehZoom.set(125)), true, 'taken');
  await t.settle();
  t.eq(await t.see(() => [document.documentElement.getAttribute('data-zoom'), ParsehZoom.factor(), localStorage.getItem('parseh_zoom')]), ['125', 1.25, '125'], 'in force, and kept');
  t.eq(await rect(), [40, 30, 100, 50], 'a thing put at a place is measured at that place');
  t.eq(await t.see(() => Math.round(innerWidth)), Math.round(wide / 1.25), 'and the window is as wide as the page sees it');
  t.eq(await t.sideways(), 0, 'nothing goes past the side');
  t.has(await made(t, 'width: 50vw'), /^width: calc\(50vw \/ var\(--z, 1\)\);?$/, 'a length of the window is divided by the zoom');
  t.has(await made(t, 'width: calc(100vh - 3rem)'), /100vh \/ var\(--z, 1\)/, 'inside a sum too');
  t.eq(await made(t, '--said: "a 5vh"'), '--said: "a 5vh";', 'and never inside a name');
  t.eq([await made(t, '--said: url(a100vw.png) 10vh'), await made(t, 'width: calc(82vw / var(--z, 1))')], ['--said: url(a100vw.png) calc(10vh / var(--z, 1));', 'width: calc(82vw / var(--z, 1));'], 'nor inside an address, nor twice');
  t.eq(await t.see(() => { const all = [...document.styleSheets, ...document.adoptedStyleSheets].flatMap(s => { try { return [...s.cssRules]; } catch { return []; } }).filter(r => r.media && r.media.mediaText === 'print').flatMap(r => [...r.cssRules]).filter(r => r.selectorText === ':root' && r.style.zoom);
    return all.map(r => [r.style.zoom, r.style.getPropertyPriority('zoom'), r.style.getPropertyValue('--z').trim()]); }), [['1', 'important', '1']], 'on paper it is at its own size');
  t.eq(await t.see(() => ParsehZoom.reset()), true, 'back');
  await t.settle();
  t.eq(await t.see(() => [document.documentElement.getAttribute('data-zoom'), document.documentElement.style.zoom, /native code/.test(Element.prototype.getBoundingClientRect), innerWidth, localStorage.getItem('parseh_zoom')]),
    [null, '', true, wide, null], 'everything as it was');
});
page('zoom: a window too narrow for what was chosen', {...HUB, form: 'mobile', storage: {parseh_zoom: '150'}}, async t => {
  const said = () => t.see(() => [ParsehZoom.applied(), ParsehZoom.get(), localStorage.getItem('parseh_zoom')]);
  const [now, chosen, kept] = await said(), most = await t.see(() => ParsehZoom.allowedMax());
  t.ok(now === most && now < 150, 'the largest that fits is in force', [now, most]);
  t.eq([chosen, kept], [150, '150'], 'and the choice is not lowered');
  t.eq(await t.see(() => ParsehZoom.set(200)), 'this screen is too narrow for more', 'a larger one is refused, in words');
  t.eq((await said())[2], '150', 'and not kept');
  await t.see(() => { document.body.insertAdjacentHTML('beforeend', '<div style="width:900px;height:1px"></div>'); });
  await t.settle();
  t.eq(await t.see(() => ParsehZoom.allowedMax()), most, 'a page that goes past the side does not make the window wider: no larger size is allowed for it');
});
for (const [name, first] of [['hub', false], ['studio', true], ['decks', true]])
  page(`zoom: ${name} opens at the size it was left at`, {scene: 'core/working, ' + name, open: true, storage: {parseh_zoom: '125'}}, async t => {
    t.eq(await t.attr('html', 'data-zoom'), '125', name + ': zoomed');
    if (first) t.has(await t.see(() => document.head.querySelector('script').getAttribute('src')), '/lib/pagezoom.js', name + ': before any other script, so that it is not drawn twice');
  });
