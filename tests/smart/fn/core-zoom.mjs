// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PAGE ZOOM'S RULES (lib/pagezoom.js): its steps, and how large a page may be made on a window this wide.  What a page
   does with it: page/core-zoom.mjs. */
import { fn, script } from '../fn.mjs';

const at = (width, kept) => script('lib/pagezoom.js', {innerWidth: width, DOMRect: null, Element: {prototype: {}}, Document: {prototype: {}},
  localStorage: {getItem: k => k === 'parseh_zoom' && kept !== undefined ? kept : null, setItem() {}, removeItem() {}}}).ParsehZoom;

fn('the largest size a window allows', t => {
  const most = {100: 100, 319: 100, 351: 100, 352: 110, 390: 110, 399: 110, 400: 125, 479: 125, 480: 150, 559: 150, 560: 175, 639: 175, 640: 200, 844: 200, 1280: 200};
  t.eq(Object.fromEntries(Object.keys(most).map(w => [w, at(+w).allowedMax()])), most, 'never a page narrower than 320 of its own');
  const {fits} = at(1280);
  t.eq([[110, 352], [110, 351.9], [125, 400], [200, 640], [200, 639]].map(x => fits(...x)), [true, false, true, true, false], 'to the pixel');
  t.eq([[100, 10], [70, 10], [200, 0]].map(x => fits(...x)), [true, true, true], 'its own size and the smaller always, and any where the width is not known');
});
fn('what was kept is read as one of the steps', t => {
  t.eq([...at(1280).STEPS], [70, 80, 90, 100, 110, 125, 150, 175, 200], 'the browser\'s own steps');
  for (const [kept, is] of [['113', 110], ['150', 150], ['127', 125], ['87', 90], ['300', 200]]) t.eq(at(1280, kept).get(), is, `${kept} is ${is}`);
  for (const kept of [undefined, '', 'abc', '1.5', '49', '301', '1000']) t.eq(at(1280, kept).get(), 100, `${kept} is no size: 100`);
  t.eq(at(390, '150').get(), 150, 'what was chosen is kept as chosen on a window too narrow for it');
});
fn('a browser that cannot zoom', t => {
  const z = at(1280, '150');
  t.eq([z.applied(), z.factor()], [100, 1], 'the page is at its own size');
  t.eq([z.set(125), z.can(1), z.step(1)], Array(3).fill('this browser cannot zoom the page'), 'and the button says why');
});
