// SPDX-License-Identifier: GPL-3.0-or-later
/* THE SHEET OF ONE LATEX DRAWING (markdown/app/static/exform.js, openLatexOverlay): how it is laid out, the ink of its preview, its
   caption, and what it says of packages that are not here.  What is typed in it and where it goes in a text: page/studio-latex.mjs. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/latex: ' + scene, open: true, ...more});
const M = '.latex-modal ';
/* the sheet opened as the pages open it; what it saves is kept in window.saved */
const sheet = async (t, opts) => { await t.see(o => { window.saved = null; openLatexOverlay({...o, onSave: text => { window.saved = text; }}); }, opts); await t.settle(); await t.move(1000); await t.settle(); };
const save = async t => { await t.press(M + '[data-x="ok"]'); return t.see(() => window.saved); };
const value = (t, sel) => t.see(s => document.querySelector(s).value, M + sel);
/* the picture against the room it has, with the room's own padding off */
const fills = t => t.see(() => { const i = document.querySelector('.lx-stage img'), s = document.querySelector('.lx-stage'), c = getComputedStyle(s), r = i.getBoundingClientRect(), own = +i.style.getPropertyValue('--lx-w');
  return {share: r.width / (s.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight)), times: r.width / own, own, bent: Math.abs(r.height / r.width - i.naturalHeight / i.naturalWidth)}; });
const filled = async (t, name) => { const f = await fills(t); t.ok(f.own > 5 && f.share >= 0.7 && f.share <= 1.01 && f.times <= 12.05 && f.bent < 0.02, name, f); };
const FRACTION = '$\\displaystyle\\frac{1}{1+x^2}$';

page('the sheet of a new drawing', at('a drawing with a caption'), async t => {
  await t.press('#btn-latex-editor');
  await t.fill(M + '.lx-src', FRACTION);
  await t.move(1000);
  await t.settle();
  const [pre, ed, stage, body, foot, all] = await Promise.all(['.lx-preview-pane', '.lx-editor-pane', '.lx-stage', '.latex-modal-body', '.latex-modal-actions', ''].map(s => t.box(s ? s : '.latex-modal')));
  t.ok(pre.right <= ed.left + 1 && pre.top < ed.bottom, 'on a computer the preview is on the left, what is typed on the right', {pre, ed});
  t.ok(stage.w >= pre.w - 50 && stage.h >= 250, 'the preview has room to be looked at', stage);
  t.ok(foot.top >= body.bottom - 2 && foot.bottom <= all.bottom + 1, 'Cancel and Insert stay under what scrolls', {body, foot, all});
  t.eq(await t.see(() => [document.querySelector('.lx-layout').open, document.querySelector('.lx-natural').checked]), [false, true], 'Size and position is folded, at the natural size');
  await filled(t, 'a small drawing is made large enough to fill its room, in its own proportions');
  const ink = theme => t.see(async theme => { document.body.dataset.theme = theme; const i = document.querySelector('.lx-preview-image'), c = document.createElement('canvas'); c.width = 200; c.height = Math.max(1, Math.round(200 * i.naturalHeight / i.naturalWidth));
    const x = c.getContext('2d'); x.filter = getComputedStyle(i).filter; x.drawImage(i, 0, 0, c.width, c.height); const d = x.getImageData(0, 0, c.width, c.height).data; let sum = 0, n = 0;
    for (let k = 0; k < d.length; k += 4) if (d[k + 3] > 200) { sum += (d[k] + d[k + 1] + d[k + 2]) / 3; n++; } return [n > 50, Math.round(sum / n)]; }, theme);
  const [paper, dark] = [await ink('paper'), await ink('dark')];
  t.ok(paper[0] && paper[1] < 60, 'on paper its ink is dark', paper);
  t.ok(dark[0] && dark[1] > 180, 'and on the dark sheet it is light', dark);
});
page('the sheet of a drawing on a phone', at('a drawing with a caption', {form: 'phone'}), async t => {
  await sheet(t, {tex: FRACTION, layout: {caption: 'A caption under the drawing'}});
  const [ed, pre, foot] = await Promise.all(['.lx-editor-pane', '.lx-preview-pane', '.latex-modal-actions'].map(s => t.box(s)));
  t.ok(ed.bottom <= pre.top + 1 && Math.abs(ed.left - pre.left) <= 1, 'what is typed is above, the preview under it, neither over the other', {ed, pre});
  t.eq(await t.see(() => ['.lx-editor-pane', '.lx-preview-pane'].filter(s => { const p = document.querySelector(s); return p.scrollHeight > p.clientHeight + 1; })), [], 'and each is as tall as what it holds');
  t.ok(foot.top >= 0 && foot.bottom <= 845 && await t.sideways() <= 1, 'Cancel and Insert are on the screen, and nothing goes sideways', foot);
  await filled(t, 'the small drawing fills its room here too');
});
page('the caption of a drawing', at('a drawing with a caption'), async t => {
  await sheet(t, {tex: '\\ce{H2O}', layout: {width: 45, align: 'left', offset: 8, caption: 'Water & *care*'}});
  t.eq([await t.see(() => document.querySelector('.lx-layout').open), await value(t, '.lx-width'), await value(t, '.lx-align'), await value(t, '.lx-offset')], [true, '45', 'left', '8'], 'a drawing that has a size and a place opens with them in sight');
  const [src, cap, lay] = await Promise.all(['.lx-src', '.lx-caption', '.lx-layout'].map(s => t.box(M + s)));
  t.ok(cap.w > 100 && src.bottom <= cap.top && cap.bottom <= lay.top, 'the caption is under the LaTeX, and outside of Size and position', {src, cap, lay});
  t.eq(await value(t, '.lx-caption'), 'Water & *care*', 'with the words it had');
  t.eq(await save(t), '::::latex {width=45 align=left offset=8 caption="Water & *care*"}\n\\ce{H2O}\n::::', 'saved, it is written beside the size and the place');
  await sheet(t, {tex: '\\ce{H2O}'});
  t.eq([await value(t, '.lx-caption'), await save(t)], ['', '::::latex\n\\ce{H2O}\n::::'], 'a new drawing has none, and writes none');
  await sheet(t, {tex: '\\ce{H2O}'});
  await t.type(M + '.lx-caption', 'He said "hi"');
  t.eq([await value(t, '.lx-caption'), await save(t)], ['He said ”hi”', '::::latex {caption="He said ”hi”"}\n\\ce{H2O}\n::::'], 'a " typed in it becomes ”, which can be read back');
  await sheet(t, {tex: 'x', offset: false, layout: {caption: 'On a card'}});
  t.eq([await t.shown(M + '.lx-off'), await save(t)], [false, '::::latex {caption="On a card"}\nx\n::::'], 'on a card there is no shift sideways, and the caption is kept');
});
page('the caption of a drawing in a document', at('a drawing with a caption'), async t => {
  const fig = '#sheet figure.latex', src = () => t.see(() => document.querySelector('#sheet figure.latex img').currentSrc);
  t.eq(await t.text(fig + ' figcaption'), 'Kept as written', 'it is set under the drawing, with its emphasis');
  const was = await src();
  await t.bring(fig);
  const b = await t.box(fig);
  await t.page.mouse.move(b.left + 2, b.top + 2);
  await t.settle();
  await t.see(() => { [...document.querySelectorAll('button.rtl-edit-btn')].find(b => b.textContent.trim() === '✎').id = 'the-pencil'; });
  await t.press('#the-pencil', {scroll: false});
  t.eq([await value(t, '.lx-caption'), await value(t, '.lx-theme'), await value(t, '.lx-width')], ['Kept *as* written', 'chemistry', '45'], 'the pencil opens it as it was written');
  await t.fill(M + '.lx-caption', 'Edited, the same drawing');
  await t.press(M + '[data-x="ok"]');
  await t.move(1000);
  await t.settle();
  t.has(await t.see(() => document.querySelector('#src').value), '::::latex chemistry {width=45 caption="Edited, the same drawing"}\n\\ce{2H2 + O2 -> 2H2O}\n::::', 'saved, it is in the text');
  t.eq([await t.text(fig + ' figcaption'), await src()], ['Edited, the same drawing', was], 'and under the drawing, which was not drawn again');
});
page('the sheet where packages are missing', at('the editor, on a computer with no package'), async t => {
  await t.press('#btn-latex-editor');
  const themes = await t.texts(M + '.lx-theme option');
  t.eq(themes.length, 4, 'the default and the three themes are offered');
  t.all(themes, x => / — needs .+, not installed$/.test(x), 'and each says that something of it is not installed');
  t.has(themes[2], /^chemistry — needs \w+, \w+, \w+ and \d+ more, not installed$/, 'three by name, and how many more');
  await t.choose(M + '.lx-theme', 'default');
  await t.fill(M + '.lx-src', '\\input{zzmissingpackage}');
  await t.move(1000);
  await t.settle();
  t.has(await t.text(M + '.lx-status'), 'The package zzmissingpackage is not installed on this computer', 'a drawing that asks for a file that is not here says so');
  t.eq(await t.see(() => [...document.querySelectorAll('.lx-status a')].map(a => [a.textContent, a.getAttribute('href'), a.target, a.rel])), [['Get zzmissingpackage…', '/settings/latex/?install=zzmissingpackage', '_blank', 'noopener']], 'with the way to get it, in a tab of its own');
  for (const w of [1280, 390]) {
    await t.resize(w, 844);
    const over = (await t.box(M + '.lx-theme')).right - (await t.box('.lx-editor-pane')).right;
    t.ok(over <= 1 && await t.sideways() <= 1, `${w} px: the long names push nothing out of the sheet`, over);
  }
});
