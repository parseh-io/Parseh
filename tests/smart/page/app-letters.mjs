// SPDX-License-Identifier: GPL-3.0-or-later
/* THE INTERFACE'S NASTALIQ WORDS, ALREADY SHAPED (lib/nastaliqwords.py): a device took seconds to shape them, and every tap
   waited.  Each is one glyph of a small face; the great face is for what a book says, on a computer, and for nothing on a device. */
import { page } from '../stage.mjs';

const WORDS = 'Parseh Nastaliq Words', GREAT = 'Noto Nastaliq Urdu';
/* what a page draws in the two faces, and whether the great one was asked for; a title in its own language and a reader's fourth
   level are what a book says */
const drawn = t => t.see(async ([W, G]) => { await document.fonts.ready; const in_ = {[W]: [], [G]: []};
  for (const e of document.querySelectorAll('body *')) { const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim(), f = own && e.getClientRects().length && getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/["']/g, '');
    if (f && in_[f]) in_[f].push({text: own, p4: !!e.closest('.p4'), said: !!e.closest('.p4') || /(^| )(fa|m-btitle|fa-ttl)( |$)/.test(e.className) && /(^| )book( |$)|m-book|ttl/.test(e.parentElement.className)}); }
  return {words: in_[W].map(x => x.text), great: in_[G], asked: performance.getEntriesByType('resource').some(r => /NotoNastaliqUrdu/.test(r.name)) || [...document.fonts].some(f => f.status === 'loaded' && f.family.includes(G))}; }, [WORDS, GREAT]);
/* a page's words are of the list, and nothing of the interface is in the great face; `most`: it has that many */
async function judge(t, path, {most = 0, none = true} = {}) {
  await t.open(path); const d = await drawn(t), at = path.replace(/^\/(books|youtube\/v)\/.*/, '/$1/…');
  t.eq([d.words.filter(w => !t.notes.nastaliq.includes(w)), d.great.filter(x => !x.said).map(x => x.text), d.words.length >= most], [[], [], true], `${t.form} ${at}: its Persian words are the shaped ones`); if (none) t.eq(d.asked, false, `${t.form} ${at}: the great face is not asked for`); return d;
}

page('each word is as Nastaliq draws it', {scene: 'device/every door', form: 'desk', open: true}, async t => {
  const W = t.notes.nastaliq, SIZES = [30, 32, 52, 56, 60, 88, 92];
  const at = await t.see(async ([W, SIZES]) => { for (const [n, f] of [['NQ', 'NotoNastaliqUrdu'], ['PW', 'ParsehNastaliqWords']]) document.fonts.add(await new FontFace(n, `url(/lib/fonts/${f}.woff2)`).load());
    document.body.innerHTML = ''; document.body.style.cssText = 'margin:0;background:#fff;height:9000px'; const out = []; let y = 0;
    for (const s of SIZES) { let x = 20; for (const w of W) { const two = ['NQ', 'PW'].map((f, i) => { const d = document.createElement('div'); d.lang = 'fa'; d.dir = 'rtl'; d.textContent = w; d.style.cssText = `position:absolute;left:${x}px;top:${y + i * s * 3}px;font:${s}px/1.9 ${f};color:#000;white-space:nowrap`; document.body.append(d); return d.getBoundingClientRect(); });
      const width = Math.ceil(Math.max(two[0].width, two[1].width)) + 40; out.push({w, s, x: x - 20, y, width, d: [two[0].width - two[1].width, two[0].height - two[1].height].map(Math.abs)}); x += width + 20; if (x > 900) { x = 20; y += s * 6; } } y += s * 6; }
    await document.fonts.ready; return out; }, [W, SIZES]);
  t.eq([W.length > 5, at.filter(a => a.d[0] > .1 || a.d[1] > 0).map(a => a.w + ' ' + a.s)], [true, []], 'as wide, and its line as tall');
  const shot = (await t.page.screenshot({fullPage: true})).toString('base64');
  const off = await t.see(async ([d, at]) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0);
    const ink = (x, y, w, h) => { const p = g.getImageData(x, y, w, h).data; let n = 0, sx = 0, sy = 0; for (let k = 0; k < p.length; k += 4) { const v = 255 - (p[k] + p[k + 1] + p[k + 2]) / 3; if (v) { const j = k / 4; n += v; sx += (j % w) * v; sy += Math.floor(j / w) * v; } } return [n, sx / n, sy / n]; };
    return at.map(a => { const [m, n] = [0, 1].map(k => ink(a.x, a.y + k * a.s * 3, a.width, a.s * 3)); return {w: a.w, s: a.s, ink: Math.abs(n[0] / m[0] - 1), dx: Math.abs(n[1] - m[1]), dy: Math.abs(n[2] - m[2]), some: m[0] > 0}; }).filter(a => !a.some || a.ink >= .04 || a.dx >= .5 || a.dy >= 1); }, [shot, at]);
  t.eq(off, [], 'with the same ink, within 4 in 100, in the same place, within a pixel: a dot missing or a letter elsewhere is more');
});
page('a computer’s pages', {scene: 'device/every door', form: 'desk', storage: {bk_no4: '0', bk_no3: '0'}, refusals: [/timings\.json/]}, async t => {
  for (const [p, most] of [['/', 6], ['/studio/', 1], ['/settings/', 1], ['/exercises/', 1]]) await judge(t, p, {most}); for (const p of ['/youtube/', '/books/', '/m/books/', '/m/videos/']) await judge(t, p, {none: false});
  const d = await judge(t, t.notes.persian, {most: 1, none: false}); t.eq([d.asked, d.great.some(x => x.p4)], [true, true], 'a book’s fourth level is drawn in the great face'); await t.see(() => ParsehGear.mounted().open('levels')); await t.settle();
  t.eq(await t.see(() => [[...document.querySelectorAll('main .p4')].every(e => e.getClientRects().length > 0), document.querySelector('[data-toggle=no4]').getClientRects().length > 0, !!document.querySelector('.pg-panel [data-pg-row=levels] .pg-lv[data-pg-level=alt]')]), [true, true, true], 'shown, with its button and its line in the ⚙');
});
page('a telephone’s pages', {scene: 'device/every door', form: 'mobile'}, async t => { await judge(t, '/', {most: 6}); await judge(t, '/studio/', {most: 1}); await judge(t, '/m/videos/', {none: false}); });
page('a device draws nothing in the great face', {scene: 'app', form: 'phone', storage: {bk_no4: '0', bk_no3: '0'}, refusals: [/timings\.json/]}, async t => {
  await judge(t, '/', {most: 6}); for (const p of ['/m/settings/', '/m/videos/', '/m/books/', '/exercises/']) await judge(t, p); await judge(t, t.notes.at['a reader (fa)']); await t.see(() => ParsehGear.mounted().open('levels')); await t.settle();
  t.eq(await t.see(() => { const seen = s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length > 0).length, line = l => !!document.querySelector(`.pg-panel [data-pg-row=levels] .pg-lv[data-pg-level=${l}]`); return [seen('main .p4'), seen('[data-toggle=no4]'), line('alt'), seen('main .p3') === document.querySelectorAll('main .p3').length && seen('main .p3') > 0, line('bare'), localStorage.getItem('bk_no4')]; }), [0, 0, false, true, true, '0'], 'a book has no fourth level there, the third as ever; what was chosen for the fourth is left as it was');
});
