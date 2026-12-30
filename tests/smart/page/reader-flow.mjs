// SPDX-License-Identifier: GPL-3.0-or-later
/* THE CHUNKS SIDE BY SIDE (lib/chunkflow.js, lib/parseh.css): a level of chunks laid along the line, each a column with its
   gloss under it, the vocabulary below them; the pencil and the flag beside a column; what is copied from it.
   Scenes: scenes/reader-shelf.py. */
import { page } from '../stage.mjs';
import { flip, gear, kept, NO_SOUND, reach, row, said, say, shut } from '../scenes/reader-hands.mjs';

const at = (code, more = {}) => ({scene: `reader/${code}`, form: 'desk', open: true, refusals: NO_SOUND, ...more});
const laid = (code, more = {}) => at(code, {storage: {bk_flow: '1'}, ...more});
const lay = async (t, how) => { await reach(t, 'flow'); await say(t, row('flow') + ' .pg-chip', how); await shut(t); };
const chips = t => t.see(s => [...document.querySelectorAll(s)].map(c => [c.textContent, c.getAttribute('aria-checked') === 'true', c.disabled]), row('flow') + ' .pg-chip');

/* every box the level draws, and what a person sees of its first line of chunks */
const boxes = t => t.see(() => { scrollTo(0, 0); return [...document.querySelectorAll('main .pass.p2, main .pass.p2 .row, main .pass.p2 .fa, main .pass.p2 .gl, main .pass.p2 .gl > *')].map(e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height].map(v => Math.round(v * 10) / 10).join(' '); }).join('\n'); });
const flow = t => t.see(() => {
  const rtl = document.documentElement.dir === 'rtl', box = e => e.getBoundingClientRect(), shown = e => !!e && e.getClientRects().length > 0, ink = e => getComputedStyle(e).color;
  const p2 = [...document.querySelectorAll('main .pass.p2')].find(p => p.querySelectorAll(':scope > .row').length >= 3), rows = [...p2.querySelectorAll(':scope > .row')], R = rows.map(box), P = box(p2);
  // where the words of an element begin: the right edge of its text in a right-to-left book
  const edge = e => { const g = document.createRange(); g.selectNodeContents(e); const b = g.getBoundingClientRect(); return rtl ? b.right : b.left; };
  const cols = rows.filter(r => r.querySelector('.gl')).map(r => { const fa = r.querySelector('.fa'), gl = r.querySelector('.gl');
    return {under: box(gl).top >= box(fa).bottom - 1, off: Math.max(0, ...['.kana', '.tr', '.en'].map(s => gl.querySelector(s)).filter(e => shown(e) && e.textContent.trim()).map(e => Math.abs(edge(e) - edge(fa)))),
            wide: Math.abs(box(r).width - Math.max(box(fa).width, box(gl).width)), voc: shown(gl.querySelector('.voc'))}; });
  const one = rows.find(r => (r.querySelector('.gl .tr') || {textContent: ''}).textContent.trim()), fv = p2.querySelector(':scope > .fvoc');
  return {rtl, n: rows.length, line: R.filter(b => Math.abs(b.top - R[0].top) < 12).length, start: Math.abs(rtl ? P.right - R[0].right : R[0].left - P.left), next: rtl ? R[1].right < R[0].left : R[1].left > R[0].right,
          past: Math.max(...R.map(b => Math.max(P.left - b.left, b.right - P.right))), cols, gloss: rows.some(r => shown(r.querySelector('.gl'))),
          muted: one && ink(one.querySelector('.tr')) !== ink(one.querySelector('.fa')), upright: one && getComputedStyle(one.querySelector('.tr')).fontStyle, inked: one && ink(one.querySelector('.en')) === ink(one.querySelector('.fa')),
          words: rows.map(r => r.querySelector('.gl .voc')).filter(Boolean).map(v => v.textContent),
          block: shown(fv) ? {says: [...fv.children].map(l => l.textContent), below: box(fv).top - Math.max(...R.map(b => b.bottom)), wide: Math.abs(box(fv).width - P.width)} : null};
});

for (const [code, form] of [['fa', 'desk'], ['en', 'desk'], ['ja', 'desk'], ['zh', 'desk'], ['old-fa', 'desk'], ['fa', 'mobile'], ['en', 'mobile'], ['ja', 'mobile']])
  page(`the chunks side by side: ${code}, ${form}`, at(code, {form}), async t => {
    await t.move(3000);                    // an old reader makes room for its header once its buttons are in
    const was = await boxes(t), f0 = await flow(t);
    t.eq([f0.line, f0.block, f0.cols.some(c => c.voc)], [1, null, true], 'to begin with each chunk is on a row of its own, its vocabulary in it');
    await reach(t, 'flow');
    t.eq(await chips(t), [['In rows', true, false], ['Side by side', false, false]], 'the gear offers the two');
    t.eq(await said(t, 'flow'), {name: 'Chunks laid out', help: 'In rows: each chunk on a row of its own, its gloss beside it. Side by side: the chunks follow one another along the line, each with its transliteration and its meaning under it, and the vocabulary below them.', why: ''}, 'and says what they are');
    await say(t, row('flow') + ' .pg-chip', 'Side by side');
    t.eq((await chips(t)).map(c => c[1]), [false, true], 'pressed, it is chosen');
    if (form === 'mobile') { await t.press('.pg-panel .pg-back'); t.has(await t.text('.pg-irow[data-pg-index=levels] .pg-isum'), / · side by side$/, 'and the index of the sheet says so'); }
    await shut(t);
    const f = await flow(t);
    t.ok(f.line >= 2 && f.past <= 0.5, 'the chunks share a line, none past the text\'s edge', [f.line, f.n, f.past]);
    t.eq([f.rtl, f.start < 1, f.next], [/fa/.test(code), true, true], 'the first where the language begins its line, the second after it');
    t.all(f.cols, c => c.under && c.wide < 1, 'each is a column, its gloss under its text');
    t.all(f.cols, c => c.off <= 2, 'the lines of a column begin on its text\'s own edge');
    t.eq([f.muted, f.upright, f.inked], [true, 'normal', true], 'the transliteration upright and muted, the meaning in the text\'s ink');
    t.eq([f.cols.some(c => c.voc), f.block && f.block.says], [false, f.words], 'the vocabulary is under them all, a line for each chunk that has some');
    t.ok(f.block.below >= -1 && f.block.wide < 1, 'as wide as the text', f.block);
    t.ok(await t.sideways() <= 0, 'the page is no wider than the window', await t.sideways());
    await t.see(() => document.querySelector('[data-toggle=nogloss]').click());
    await t.settle();
    const g = await flow(t);
    t.eq([g.gloss, g.block, g.line >= 2], [false, null, true], 'with the glosses off the chunks alone are there, still along the line');
    await t.see(() => document.querySelector('[data-toggle=nogloss]').click());
    await flip(t, 'hover');
    t.eq([(await chips(t)).map(c => c[2]), (await said(t, 'flow')).why, await t.shown('main .pass.p2')], [[true, true], 'Hover mode shows the glosses in the cloud instead.', false], 'with the cloud on the level is put away, and the row rests, saying why');
    await flip(t, 'hover');
    await shut(t);
    await t.see(() => document.querySelector('[data-toggle=no2]').click());
    await t.settle();
    t.eq(await t.shown('main .pass.p2'), false, 'the level can be put away, laid so or not');
    await t.see(() => document.querySelector('[data-toggle=no2]').click());
    await t.reload();
    const again = await flow(t);
    t.eq([again.line, again.block && again.block.says], [f.line, f.words], 'opened again, the book is laid as it was left');
    await lay(t, 'In rows');
    const is = (await boxes(t)).split('\n'), before = was.split('\n');
    t.eq([is.length, is.map((b, i) => [before[i], b]).filter(([a, b]) => a !== b)], [before.length, []], 'In rows: the page is what it was, to the tenth of a pixel');
  });

/* ---------------- a reading over some of the chunks of a line and not over others */
for (const [code, form] of [['ruby-ja', 'desk'], ['ruby-zh', 'desk'], ['ruby-ja', 'mobile'], ['ruby-zh', 'mobile']])
  page(`columns with a reading over some of them: ${code}, ${form}`, laid(code, {form}), async t => {
    const m = await t.see(() => {
      const p2 = [...document.querySelectorAll('main .pass.p2')].filter(p => p.querySelector('.fa rt') && [...p.querySelectorAll(':scope > .row')].some(r => !r.querySelector('.fa rt'))).pop(), g = document.createRange();
      const cols = [...p2.querySelectorAll(':scope > .row')].map(r => { const fa = r.querySelector('.fa'), w = document.createTreeWalker(fa, NodeFilter.SHOW_TEXT); let b = null;
        for (let n; (n = w.nextNode());) if (!n.parentNode.closest('rt, rp') && /\S/.test(n.nodeValue)) { g.selectNodeContents(n); b = g.getClientRects()[0]; break; }
        return {ruby: !!fa.querySelector('rt'), top: b.top, bottom: b.bottom, gl: r.querySelector('.gl').getBoundingClientRect().top}; });
      return cols.filter(c => c.top < cols[0].bottom && c.bottom > cols[0].top); });
    t.eq([m.length >= 2, m.some(c => c.ruby), m.some(c => !c.ruby)], [true, true, true], 'a line has columns of both kinds');
    t.all(m, c => Math.abs(c.top - m[0].top) <= 1 && Math.abs(c.gl - m[0].gl) <= 1, 'their words stand on one line, and their glosses begin level');
  });

/* ---------------- the pencil of a column and the flag beside it cover no letter */
const PEN = n => {
  const row = document.querySelector(`main .pass.p2 .row[data-c="${n}"]`), r = row.getBoundingClientRect(), pen = document.getElementById('chpen').getBoundingClientRect(), fe = document.querySelector('.later-flag'), flag = fe && fe.getClientRects().length ? fe.getBoundingClientRect() : null;
  const meet = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5, out = [], ctx = document.createElement('canvas').getContext('2d'), g = document.createRange(), w = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT);
  // the box of a run of text is as tall as its font; what is drawn in it is what a canvas measures of these letters
  const ink = (t, b) => { const c = getComputedStyle(t.parentNode); ctx.font = `${c.fontStyle} ${c.fontWeight} ${c.fontSize} ${c.fontFamily}`; const m = ctx.measureText(t.nodeValue), k = b.height / (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent); if (!(k > 0.8 && k < 1.25)) return b;
    const line = b.top + m.fontBoundingBoxAscent * k; return {left: b.left, right: b.right, top: Math.max(b.top, line - m.actualBoundingBoxAscent * k), bottom: Math.min(b.bottom, line + m.actualBoundingBoxDescent * k)}; };
  for (let x; (x = w.nextNode());) if (/\S/.test(x.nodeValue)) { g.selectNodeContents(x); for (const b of g.getClientRects()) if (b.width) for (const [who, p] of [['pencil', pen], ['flag', flag]]) if (p && meet(p, ink(x, b))) out.push(`the ${who} is on «${x.nodeValue.trim().slice(0, 20)}»`); }
  const off = p => Math.max(p.left - r.right, r.left - p.right, p.top - r.bottom, r.top - p.bottom);
  if (flag && meet(pen, flag)) out.push('the two are on one another');
  if (Math.min(off(pen), flag ? off(flag) : Infinity) > 8) out.push('neither is at the column');
  for (const p of [pen, flag]) if (p && !(p.left >= 0 && p.right <= innerWidth && p.top >= 0)) out.push('past the window');
  return [...new Set(out)];
};
for (const [code, width] of [['fa', 1280], ['en', 1280], ['ruby-ja', 1280], ['ruby-zh', 1280], ['fa', 620], ['en', 620], ['ja', 620], ['en', 430], ['fa', 430]])
  page(`the pencil of a column: ${code}, ${width} wide`, laid(code), async t => {
    if (width !== 1280) await t.resize(width, 800);
    const ns = await t.see(() => { const all = [...document.querySelectorAll('main .pass.p2')].filter(p => p.querySelector(':scope > .row')), more = all.filter(p => new Set([...p.querySelectorAll(':scope > .row')].map(r => Math.round(r.getBoundingClientRect().top / 8))).size >= 2 || p.querySelector('rt'));
      return (more.length ? more : all).slice(0, 2).flatMap(p => [...p.querySelectorAll(':scope > .row')].map(r => r.dataset.c)); });
    const bad = [];
    for (const n of ns) {
      await t.page.mouse.move(2, 2);
      await t.settle();
      await t.over(`main .pass.p2 .row[data-c="${n}"] .fa`);
      if (!await t.shown('#chpen')) bad.push([n, 'no pencil']); else bad.push(...(await t.see(PEN, n)).map(x => [n, x]));
    }
    t.eq([ns.length > 2, bad], [true, []], 'on every chunk it stands at the column with the flag, inside the window, on no letter');
  });

/* ---------------- a chapter that comes later, a chunk written again, another page of the browser */
page('the chunks side by side: what comes after', at('lazy-fa'), async t => {
  const whole = () => t.see(() => { const all = [...document.querySelectorAll('main .pass.p2')]; return [all.length, all.filter(p => p.querySelectorAll(':scope > .fvoc').length !== (p.querySelector('.row .gl .voc') ? 1 : 0)).length]; });
  await t.see(() => { localStorage.setItem('bk_flow', '1'); dispatchEvent(new StorageEvent('storage', {key: 'bk_flow', newValue: '1'})); });
  await t.settle();
  const [n, wrong] = await whole();
  t.eq([(await flow(t)).line >= 2, wrong], [true, 0], 'chosen in another page of the browser, it is so here');
  await t.see(() => [...document.querySelectorAll('section.chapter')].pop().scrollIntoView());
  await t.settle();
  const later = await whole();
  t.eq([later[0] > n, later[1]], [true, 0], 'a chapter that comes later has its vocabulary under it too');
  await t.see(() => scrollTo(0, 0));
  await t.settle();
  const c = await t.see(() => document.querySelector('main .pass.p2 .row .gl .voc').closest('.row').dataset.c), fv = `main .pass.p2 .fvoc .fv[data-for="${c}"]`;
  await t.over(`main .pass.p2 .row[data-c="${c}"] .fa`);
  await t.press('#chpen', {scroll: false});
  const said = await t.see(() => document.getElementById('chvoc').value);
  await t.fill('#chvoc', said + ' ; side by side');
  await t.press('#chsave');
  await t.move(3000);
  t.has(await t.text(fv), 'side by side', 'a chunk\'s vocabulary written again is so in the line under them');
  t.eq((await whole())[1], 0, 'and there is still one block');
  await t.see(() => { localStorage.setItem('bk_flow', '0'); dispatchEvent(new StorageEvent('storage', {key: 'bk_flow', newValue: '0'})); });
  await t.settle();
  t.eq([(await flow(t)).line, await t.count('.fvoc')], [1, 0], 'and put back in rows there, it is in rows here');
});

for (const code of ['lazy-fa', 'en', 'ja'])
  page(`what is copied from the chunks side by side: ${code}`, laid(code), async t => {
    await t.see(() => { window.__said = []; Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: x => { __said.push(x); return Promise.resolve(); }}}); });
    const shiftAt = async ([x, y]) => { await t.page.keyboard.down('Shift'); await t.page.mouse.click(x, y); await t.page.keyboard.up('Shift'); await t.settle(); return t.see(() => __said.pop()); };
    const m = await t.see(() => {
      const rtl = document.documentElement.dir === 'rtl', p2 = [...document.querySelectorAll('main .pass.p2')].find(p => p.querySelectorAll(':scope > .row').length >= 3);
      p2.scrollIntoView({block: 'center'});
      const rows = [...p2.querySelectorAll(':scope > .row')], R = rows.map(r => r.getBoundingClientRect()), P = p2.getBoundingClientRect(), last = R.filter(b => Math.abs(b.top - R[0].top) < 12).pop(), fv = p2.querySelector('.fvoc .fv'), v = fv.getBoundingClientRect();
      const words = rows.map(r => textOf(r.querySelector('.fa')).trim()), spaced = /\S\s+\S/.test(textOf(p2.closest('.sub').querySelector('.pass.p1')).trim());
      return {between: [(rtl ? R[0].left + R[1].right : R[0].right + R[1].left) / 2, R[0].top + 12], after: [rtl ? (P.left + last.left) / 2 : (last.right + P.right) / 2, last.top + 12], room: rtl ? last.left - P.left : P.right - last.right,
              whole: words.join(spaced ? ' ' : ''), line: [v.left + 4, v.top + 4], of: textOf(p2.querySelector(`.row[data-c="${fv.dataset.for}"] .fa`))}; });
    t.eq(await shiftAt(m.between), m.whole, 'a shift-click between two columns: the sentence, as the language writes it, and no gloss');
    if (m.room > 30) t.eq(await shiftAt(m.after), m.whole, 'and after the last one');
    t.eq(await shiftAt(m.line), m.of, 'on a line of the vocabulary: the chunk it is for');
  });
