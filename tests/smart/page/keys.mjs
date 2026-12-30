// SPDX-License-Identifier: GPL-3.0-or-later
/* A HARDWARE KEYBOARD ON THE REAL PAGES (docs/app-ui.md, decision 6), a tablet held sideways: each page keeps its own
   handlers, which must answer in the app mode, and the kit's guard keeps them quiet in a field and mid-composition. */
import { page } from '../stage.mjs';
const APP = {form: 'tablet-sideways', open: true};
page('real keys: a deck', {...APP, scene: 'device/deck'}, async t => {
  await t.blur();
  await t.key('/');
  t.eq(await t.see(() => document.activeElement.id), 'ad-q', 'real keys: / on a deck goes to its filter');
  await t.key('/');
  t.eq(await t.see(() => document.querySelector('#ad-q').value), '/', 'real keys: / typed in the filter is a /');
});
page('real keys: studying', {...APP, scene: 'device/study'}, async t => {
  await t.blur();
  await t.key('Space');
  t.ok(await t.shown('#rating-bar button'), 'real keys: studying, Space shows the answer (decision 6)');
  const card = () => t.see(() => [document.querySelector('#study-counts').textContent, document.querySelector('#study-stage').textContent.trim().slice(0, 80)]);
  const was = await card();
  await t.key('3');
  const now = await card();
  t.ok(now[0] !== was[0] && now[1] !== was[1], 'real keys: studying, 3 grades it (the next card, the counts moved)', [was, now]);
});
page('real keys: the editor', {...APP, scene: 'device/editor'}, async t => {
  await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await t.type(null, '\n\nSaved by Ctrl+S\n', {settle: false});
  await t.compose('にほ', {settle: false});
  await t.key('Control+s', {settle: false});
  await t.move(1500);
  t.eq(t.wrote(/api\/docs/).length, 0, 'real keys: the editor, Ctrl+S mid-composition saves nothing');
  await t.composed('日本');
  await t.key('Control+s');
  t.has(JSON.stringify(t.wrote(/api\/docs/)), 'Saved by Ctrl+S', 'real keys: the editor, Ctrl+S saves what is typed');
});
page('real keys: the reader', {...APP, scene: 'device/reader'}, async t => {
  const at = () => t.see(() => document.querySelector('audio').currentTime);
  // two seconds at a press: ten would be past the end of the recording at once, and a second press could show nothing
  await t.see(() => { ParsehNarr.setSecs(2); document.querySelector('audio').currentTime = 1; });
  await t.settle();
  await t.blur();
  const t0 = await at();
  await t.key('ArrowRight');
  const t1 = await at();
  t.ok(t1 > t0 + 1, 'real keys: the reader, → moves the recording on', [t0, t1]);
  await t.see(() => { const f = document.createElement('input'); f.style.cssText = 'position:fixed;top:60px;left:10px;z-index:9999'; document.body.appendChild(f); f.focus(); });
  await t.key('ArrowRight');
  t.eq(await at(), t1, 'real keys: the reader, → in a field moves the caret, not the recording');
});

/* VERTICAL TEXT (section 3.10): the Japanese book's passage in columns, then the whole body set vertical (a studio
   block may be): the kit's sheet and its keyboard bar stay across, where they belong, inside the screen */
for (const form of ['phone', 'tablet-sideways']) page(`vertical text, ${form}`, {form, scene: 'device/reader-ja', open: true, refusals: [/timings\.json$/]}, async t => {
  const T = `vertical ${form}: `, narrow = t.kit === 'narrow';
  t.eq(await t.see(() => { const v = [...document.querySelectorAll('.vert')]; for (const n of v) { n.style.display = 'block'; n.hidden = false; } return v.length ? getComputedStyle(v[0]).writingMode : ''; }), 'vertical-rl', T + 'the book has its vertical passage (writing-mode vertical-rl)');
  await t.settle();
  t.ok(await t.sideways() <= 1, T + 'no sideways scroll on the page (the columns scroll inside their own box)', await t.sideways());
  for (const whole of [false, true]) {
    const W = whole ? '(the body vertical) ' : '';
    if (whole) await t.see(() => { document.documentElement.style.overflow = 'hidden'; Object.assign(document.body.style, {writingMode: 'vertical-rl', position: 'relative', boxSizing: 'border-box', margin: '0', width: '100vw', height: '100vh', overflow: 'auto'}); });
    await t.see(() => {
      const f = document.createElement('textarea'); f.className = 'dk-field'; f.id = 'vfield'; document.body.appendChild(f);
      if (window.__vbar) __vbar.remove();
      window.__vbar = Devkit.keybar([f], {buttons: [{label: 'ZWNJ', text: '‌'}, {label: '「」', wrap: ['「', '」']}]});
      window.__vs = Devkit.sheet({title: '縦書き · vertical', content: '<p>日本語の文章</p><label>A note <input class="dk-field"></label>', actions: [{label: 'Save', primary: true, run: x => x.close('save')}]});
    });
    await t.settle();
    const g = await t.see(() => { const r = __vs.el.getBoundingClientRect(), h = __vs.el.querySelector('h2'), b = h.getBoundingClientRect(); return {wm: [getComputedStyle(__vs.el).writingMode, getComputedStyle(h).writingMode], line: b.width > b.height, left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight}; });
    t.eq([g.wm, g.line], [['horizontal-tb', 'horizontal-tb'], true], T + W + 'the sheet is drawn across (horizontal-tb), its title a line');
    t.ok(g.w === t.size.w && g.h === t.size.h && (narrow ? Math.abs(g.bottom - g.h) < 2 && Math.abs(g.left) < 1 && Math.abs(g.right - g.w) < 1 && g.top > 0 : Math.abs(g.right - g.w) < 1 && Math.abs(g.top) < 1 && Math.abs(g.bottom - g.h) < 1 && g.left > 0),
         T + W + 'the sheet where it belongs (bottom on a phone, right on a tablet), inside the screen', g);
    await t.see(() => __vs.close('test'));
    await t.settle();
    await t.see(() => document.querySelector('#vfield').focus());
    await t.settle();
    const b = await t.box('.dk-keybar:not([hidden])');
    t.ok(b && b.w > b.h && Math.abs(b.bottom - b.H) < 2 && b.left > -1 && b.right < b.W + 1, T + W + 'the keyboard bar is a row across the foot', b);
    await t.see(() => { const f = document.querySelector('#vfield'); f.blur(); f.remove(); });
    await t.settle();
  }
});
